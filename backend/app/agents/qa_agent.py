from __future__ import annotations

import json
import re
from collections.abc import AsyncGenerator
from typing import Any, Iterable, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session as DBSession

from app.agents.answer_formatter import AnswerFormatter, FormattedAnswer
from app.agents.base_agent import AgentStatus, BaseAgent
from app.agents.confidence_evaluator import ConfidenceEvaluator, ConfidenceResult
from app.agents.question_classifier import QuestionClassification, QuestionClassifier
from app.models.chat import Chat, ChatRequest, ChatResponse
from app.models.customer import Customer
from app.models.knowledge import KnowledgeSearchResult
from app.models.session import Session as VisitSession
from app.services.llm_service import LLMService
from app.services.rag_service import RAGService


QA_SYSTEM_PROMPT = """你是一名专业的产品问答数字人，负责回答客户关于{product_name}的各类问题。

【回答原则】
1. 准确性：基于知识库提供准确信息，不编造内容
2. 专业性：使用专业术语时给予解释，确保客户理解
3. 友好性：保持亲切友好的语气，让客户感到被重视
4. 引导性：在回答问题的同时，引导客户深入了解产品

【问题类型处理策略】
- 产品功能问题：详细解答，可配合演示
- 价格问题：提供价格区间，引导线下详谈
- 竞品对比：客观分析差异，突出自身优势
- 售后问题：介绍售后政策，消除客户顾虑
- 无法回答的问题：诚实告知，建议咨询人工客服

【知识库】
{knowledge_context}

【对话历史】
{conversation_history}
"""


class QAAgent(BaseAgent):
    """问答 Agent：分类、RAG、置信度评估、转接策略和上下文记忆。"""

    name = "qa-agent"

    def __init__(
        self,
        llm_service: LLMService,
        rag_service: RAGService,
        db: DBSession,
        product_name: str = "智售通",
        retrieval_top_k: int = 5,
        history_limit: int = 8,
    ):
        super().__init__()
        self.llm_service = llm_service
        self.rag_service = rag_service
        self.db = db
        self.product_name = product_name
        self.retrieval_top_k = retrieval_top_k
        self.history_limit = history_limit
        self.classifier = QuestionClassifier()
        self.confidence_evaluator = ConfidenceEvaluator()
        self.formatter = AnswerFormatter()

    async def run(self, payload: dict) -> dict:
        response = await self.answer(ChatRequest(**payload))
        return response.model_dump()

    async def answer(self, request: ChatRequest) -> ChatResponse:
        self.status = AgentStatus.RUNNING
        question = request.question.strip()
        visit_session = self._ensure_visit_session(request.session_id, request.customer_id, request.tenant_id)

        try:
            history = self.history(session_id=visit_session.id, limit=self.history_limit, tenant_id=visit_session.tenant_id)
            classification = self.classifier.classify(question)
            references = await self._retrieve(question, tenant_id=visit_session.tenant_id)
            confidence = self.confidence_evaluator.evaluate(
                question=question,
                classification=classification,
                retrieval_results=references,
                history_size=len(history),
            )

            knowledge_context = self._knowledge_context(references)
            conversation_history = self._conversation_history(history)
            raw_answer = await self._generate_raw_answer(
                question=question,
                classification=classification,
                confidence=confidence,
                knowledge_context=knowledge_context,
                conversation_history=conversation_history,
            )
            formatted = self.formatter.format(
                raw_answer=raw_answer,
                classification=classification,
                confidence=confidence,
                references=references,
            )

            self._persist_messages(
                visit_session=visit_session,
                question=question,
                formatted=formatted,
                classification=classification,
                confidence=confidence,
                references=references,
            )
            self.record_event(
                "qa_answer",
                {
                    "session_id": visit_session.id,
                    "question_type": classification.question_type,
                    "classification_score": classification.score,
                    "confidence": confidence.score,
                    "confidence_threshold": confidence.threshold,
                    "is_confident": confidence.is_confident,
                    "references": [item.title for item in references],
                    "redirect": formatted.redirect,
                },
            )
            self.status = AgentStatus.COMPLETED

            return ChatResponse(
                answer=formatted.answer,
                references=[item.title for item in references],
                session_id=visit_session.id,
                mode="hybrid",
                question_type=classification.question_type,
                confidence=confidence.score,
                confidence_threshold=confidence.threshold,
                strategy=classification.strategy,
                redirect=formatted.redirect,
                suggested_actions=formatted.suggested_actions,
            )
        except Exception as exc:
            self.db.rollback()
            self.fail(exc)
            raise

    async def stream_answer(self, request: ChatRequest, chunk_size: int = 40) -> AsyncGenerator[dict[str, Any], None]:
        response = await self.answer(request)
        yield {"type": "references", "session_id": response.session_id, "references": response.references}
        for chunk in self.chunk_text(response.answer, size=chunk_size):
            yield {"type": "delta", "session_id": response.session_id, "content": chunk}
        yield {"type": "done", "session_id": response.session_id, "answer": response.answer}

    def history(self, session_id: str, limit: int, tenant_id: Optional[str] = None) -> list[Chat]:
        stmt = select(Chat).where(Chat.session_id == session_id).order_by(Chat.created_at.desc()).limit(limit)
        if tenant_id:
            stmt = stmt.where(Chat.tenant_id == tenant_id)
        return list(reversed(self.db.scalars(stmt).all()))

    def chunk_text(self, text: str, size: int = 40) -> list[str]:
        if size <= 0:
            return [text]
        return [text[index : index + size] for index in range(0, len(text), size)]

    async def _retrieve(self, question: str, tenant_id: str = "default-tenant") -> list[KnowledgeSearchResult]:
        try:
            return await self.rag_service.search(question, k=self.retrieval_top_k, tenant_id=tenant_id)
        except TypeError:
            return await self.rag_service.search(question)
        except Exception as exc:
            self.record_event("qa_retrieval_failed", {"error": str(exc)})
            return []

    async def _generate_raw_answer(
        self,
        question: str,
        classification: QuestionClassification,
        confidence: ConfidenceResult,
        knowledge_context: str,
        conversation_history: str,
    ) -> str:
        if self._should_handoff_without_llm(classification, confidence):
            return classification.template or "这个问题我需要确认一下，稍后给您详细解答"

        if classification.question_type == "price" and not knowledge_context:
            return self._fallback_raw_answer(question, classification.question_type, knowledge_context)

        system_prompt = QA_SYSTEM_PROMPT.format(
            product_name=self.product_name,
            knowledge_context=knowledge_context or "暂无命中的知识库内容。",
            conversation_history=conversation_history or "暂无历史对话。",
        )
        prompt = self._build_user_prompt(question, classification, confidence)
        answer = await self.llm_service.generate(prompt, system_prompt=system_prompt)
        if not answer.strip() or answer.startswith("这是智售通本地降级回答"):
            return self._fallback_raw_answer(question, classification.question_type, knowledge_context)
        return answer.strip()

    def _should_handoff_without_llm(
        self,
        classification: QuestionClassification,
        confidence: ConfidenceResult,
    ) -> bool:
        if classification.question_type == "price":
            return False
        return not confidence.is_confident or classification.question_type == "unknown"

    def _build_user_prompt(
        self,
        question: str,
        classification: QuestionClassification,
        confidence: ConfidenceResult,
    ) -> str:
        return (
            f"客户问题：{question}\n"
            f"问题类型：{classification.question_type}\n"
            f"回答策略：{classification.strategy}\n"
            f"系统置信度：{confidence.score:.2f} / 阈值 {confidence.threshold:.2f}\n\n"
            "请按以下要求回答：\n"
            "1. 只使用系统提示词中的知识库和对话历史，不确定的信息要明确说明需要确认。\n"
            "2. 回答控制在3到5句话，先正面回应，再给客户下一步引导。\n"
            "3. 价格问题只能提供影响报价的因素或知识库已有范围，最终报价引导销售经理确认。\n"
            "4. 竞品问题保持客观，不贬低其他产品，突出适用场景和差异化价值。\n"
            "5. 技术问题可用简短链路描述架构，术语后补一句通俗解释。"
        )

    def _fallback_raw_answer(self, question: str, question_type: str, knowledge_context: str) -> str:
        evidence = self._evidence_summary(knowledge_context)
        if question_type == "technical":
            if not evidence:
                return "当前知识库还没有足够技术依据，我建议由技术同事确认后再给您完整答复。"
            return (
                f"针对“{question}”，当前可确认的信息是：{evidence}"
                " 技术链路可按“客户问题 -> 问题分类 -> 知识库检索 -> 大模型生成 -> 置信度评估 -> 自动回复或转人工”展示。"
            )
        if question_type == "competitor":
            if not evidence:
                return "目前知识库没有足够竞品资料，我可以先记录您关注的对比维度，再由团队补充确认。"
            return (
                f"针对“{question}”，建议从业务适配、部署成本、知识库准确性、数字人交互和会议沉淀能力客观比较。"
                f" 结合当前知识库，{evidence}"
            )
        if question_type == "price":
            if evidence:
                return f"关于价格，当前知识库可参考的信息是：{evidence}"
            return "智售通费用通常会受部署方式、知识库规模、语音和数字人调用量、以及系统集成范围影响。"
        if question_type == "product":
            if evidence:
                return f"针对“{question}”，根据当前知识库，{evidence}"
            return "当前知识库还没有命中足够产品信息，我会先记录这个问题并请产品同事补充确认。"
        return "这个问题我需要确认一下，稍后给您详细解答。"

    def _evidence_summary(self, knowledge_context: str, max_chars: int = 260) -> str:
        if not knowledge_context:
            return ""
        cleaned = re.sub(r"\s+", " ", knowledge_context).strip()
        cleaned = re.sub(r"- [^：:]{1,80}[：:]", "", cleaned)
        return cleaned[:max_chars].rstrip("，。；; ") + "。"

    def _knowledge_context(self, references: Iterable[KnowledgeSearchResult]) -> str:
        context_lines = []
        for item in list(references)[: self.retrieval_top_k]:
            content = re.sub(r"\s+", " ", item.content).strip()
            if len(content) > 500:
                content = f"{content[:500]}..."
            context_lines.append(f"- {item.title}（score={item.score:.2f}）：{content}")
        return "\n".join(context_lines)

    def _conversation_history(self, history: list[Chat]) -> str:
        if not history:
            return ""
        role_names = {"user": "客户", "assistant": "数字人"}
        return "\n".join(f"{role_names.get(message.role, message.role)}：{message.content}" for message in history[-8:])

    def _persist_messages(
        self,
        visit_session: VisitSession,
        question: str,
        formatted: FormattedAnswer,
        classification: QuestionClassification,
        confidence: ConfidenceResult,
        references: list[KnowledgeSearchResult],
    ) -> None:
        references_json = json.dumps(
            [
                {
                    "title": item.title,
                    "document_id": item.document_id,
                    "score": item.score,
                    "preview": item.content[:160],
                }
                for item in references
            ],
            ensure_ascii=False,
        )
        metadata = {
            "strategy": classification.strategy,
            "confidence_threshold": confidence.threshold,
            "is_confident": confidence.is_confident,
            "redirect": formatted.redirect,
            "suggested_actions": formatted.suggested_actions,
            "confidence_reasons": confidence.reasons,
        }
        try:
            self.db.add(
                Chat(
                    session_id=visit_session.id,
                    tenant_id=visit_session.tenant_id,
                    customer_id=visit_session.customer_id,
                    role="user",
                    content=question,
                    intent=classification.question_type,
                    confidence=confidence.score,
                )
            )
            self.db.add(
                Chat(
                    session_id=visit_session.id,
                    tenant_id=visit_session.tenant_id,
                    customer_id=visit_session.customer_id,
                    role="assistant",
                    content=formatted.answer,
                    intent=classification.question_type,
                    confidence=confidence.score,
                    references_json=json.dumps({"references": json.loads(references_json), **metadata}, ensure_ascii=False),
                )
            )
            self.db.commit()
        except Exception as exc:
            self.db.rollback()
            self.record_event("qa_persist_failed", {"error": str(exc)})

    def _ensure_visit_session(self, session_id: str, customer_id: Optional[str], tenant_id: Optional[str]) -> VisitSession:
        resolved_session_id = (session_id or "default").strip() or "default"
        resolved_customer_id = (customer_id or "default-customer").strip() or "default-customer"
        resolved_tenant_id = (tenant_id or "default-tenant").strip() or "default-tenant"

        customer = self.db.get(Customer, resolved_customer_id)
        if not customer:
            customer = Customer(id=resolved_customer_id, tenant_id=resolved_tenant_id, name="默认客户", company="演示客户", stage="demo")
            self.db.add(customer)
            self.db.flush()
        else:
            resolved_tenant_id = customer.tenant_id

        visit_session = self.db.get(VisitSession, resolved_session_id)
        if not visit_session:
            visit_session = VisitSession(
                id=resolved_session_id,
                tenant_id=resolved_tenant_id,
                customer_id=customer.id,
                title="售前问答会话",
                status="active",
                visit_type="demo",
            )
            self.db.add(visit_session)
            self.db.flush()
        return visit_session
