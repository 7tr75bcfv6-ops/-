from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable, List

from app.agents.question_classifier import QuestionClassification
from app.models.knowledge import KnowledgeSearchResult


@dataclass(frozen=True)
class ConfidenceResult:
    score: float
    threshold: float
    is_confident: bool
    reasons: List[str] = field(default_factory=list)
    retrieval_score: float = 0.0
    evidence_coverage: float = 0.0


class ConfidenceEvaluator:
    """综合评估问答可回答性。

    分数不是 LLM 的“自信”，而是系统对当前答案是否应自动回复的判断：
    分类越明确、知识库证据越相关、问题越完整、上下文越充分，分数越高。
    """

    def evaluate(
        self,
        question: str,
        classification: QuestionClassification,
        retrieval_results: List[KnowledgeSearchResult],
        history_size: int = 0,
    ) -> ConfidenceResult:
        reasons: List[str] = []
        question_text = question.strip()

        classification_component = self._classification_component(classification, reasons)
        retrieval_component, retrieval_score, evidence_coverage = self._retrieval_component(
            question_text,
            retrieval_results,
            reasons,
        )
        clarity_component = self._clarity_component(question_text, reasons)
        history_component = self._history_component(history_size, reasons)

        score = classification_component + retrieval_component + clarity_component + history_component
        score = self._apply_business_caps(score, classification, retrieval_results, reasons)
        normalized_score = round(max(0.0, min(1.0, score)), 2)

        return ConfidenceResult(
            score=normalized_score,
            threshold=classification.confidence_threshold,
            is_confident=normalized_score >= classification.confidence_threshold,
            reasons=reasons,
            retrieval_score=round(retrieval_score, 2),
            evidence_coverage=round(evidence_coverage, 2),
        )

    def _classification_component(self, classification: QuestionClassification, reasons: List[str]) -> float:
        if classification.question_type == "unknown":
            reasons.append("问题类型暂不明确")
            return 0.08

        base = 0.16 + min(0.18, classification.score * 0.18)
        keyword_text = "、".join(classification.matched_keywords[:4]) or "规则特征"
        reasons.append(f"识别为{classification.question_type}问题，命中特征：{keyword_text}")
        return base

    def _retrieval_component(
        self,
        question: str,
        retrieval_results: List[KnowledgeSearchResult],
        reasons: List[str],
    ) -> tuple[float, float, float]:
        if not retrieval_results:
            reasons.append("知识库未命中")
            return 0.0, 0.0, 0.0

        scores = [max(0.0, min(1.0, float(result.score or 0.0))) for result in retrieval_results]
        best_score = max(scores)
        average_top_score = sum(scores[:3]) / min(3, len(scores))
        evidence_coverage = self._evidence_coverage(question, [result.content for result in retrieval_results[:5]])
        count_bonus = min(0.06, len(retrieval_results) * 0.015)
        component = best_score * 0.18 + average_top_score * 0.08 + evidence_coverage * 0.16 + count_bonus

        reasons.append(
            f"知识库命中{len(retrieval_results)}条，最高相关度{best_score:.2f}，证据覆盖{evidence_coverage:.2f}"
        )
        return min(0.48, component), best_score, evidence_coverage

    def _clarity_component(self, question: str, reasons: List[str]) -> float:
        if len(question) < 4:
            reasons.append("问题过短，语义信息不足")
            return 0.0

        component = 0.06
        if len(question) >= 8:
            component += 0.04
        if any(mark in question for mark in ("?", "？", "吗", "么", "如何", "怎么", "能否", "是否")):
            component += 0.03
        if len(question) > 120:
            component -= 0.03

        reasons.append("问题表达较完整")
        return max(0.0, min(0.13, component))

    def _history_component(self, history_size: int, reasons: List[str]) -> float:
        if history_size <= 0:
            return 0.0
        component = min(0.08, history_size * 0.015)
        reasons.append(f"存在{history_size}条上下文历史")
        return component

    def _apply_business_caps(
        self,
        score: float,
        classification: QuestionClassification,
        retrieval_results: List[KnowledgeSearchResult],
        reasons: List[str],
    ) -> float:
        if classification.question_type == "price":
            reasons.append("价格问题涉及商务条款，自动回答上限受控")
            return min(score, 0.65)

        if classification.question_type == "unknown":
            if retrieval_results:
                reasons.append("问题类型不明确，但存在可参考知识库证据")
                return min(score, 0.42)
            reasons.append("未知问题缺少知识库证据，建议转人工确认")
            return min(score, 0.29)

        if classification.question_type in {"product", "technical", "competitor"} and not retrieval_results:
            reasons.append("缺少知识库依据，自动回答上限受控")
            return min(score, classification.confidence_threshold - 0.05)

        return score

    def _evidence_coverage(self, question: str, evidence_parts: Iterable[str]) -> float:
        query_terms = self._terms(question)
        if not query_terms:
            return 0.0

        evidence_text = " ".join(evidence_parts).lower()
        if not evidence_text.strip():
            return 0.0

        covered = [term for term in query_terms if term in evidence_text]
        return len(covered) / len(query_terms)

    def _terms(self, text: str) -> List[str]:
        normalized = text.strip().lower()
        english_terms = re.findall(r"[a-z0-9_+-]{2,}", normalized)
        chinese_text = re.sub(r"[^\u4e00-\u9fff]", "", normalized)
        chinese_terms = [chinese_text[index : index + 2] for index in range(max(0, len(chinese_text) - 1))]
        domain_terms = [
            term
            for term in (
                "智售通",
                "数字人",
                "知识库",
                "会议纪要",
                "客户洞察",
                "私有化",
                "价格",
                "竞品",
                "部署",
                "架构",
                "接口",
                "安全",
                "离线",
            )
            if term.lower() in normalized
        ]
        terms = [*domain_terms, *english_terms, *chinese_terms[:16]]
        return list(dict.fromkeys(term for term in terms if len(term) >= 2))
