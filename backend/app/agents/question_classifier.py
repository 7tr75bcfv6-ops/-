from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Mapping


QUESTION_STRATEGIES = {
    "product": {"strategy": "直接回答+功能演示", "confidence_threshold": 0.7},
    "price": {
        "strategy": "转交销售/提供报价范围",
        "confidence_threshold": 0.5,
        "redirect": "这个问题涉及具体商务细节，请我们的销售经理为您详细解答",
    },
    "competitor": {"strategy": "客观对比+差异化优势", "confidence_threshold": 0.6},
    "technical": {"strategy": "技术细节+架构图展示", "confidence_threshold": 0.7},
    "unknown": {
        "strategy": "诚实承认+承诺跟进",
        "confidence_threshold": 0.3,
        "template": "这个问题我需要确认一下，稍后给您详细解答",
    },
}


@dataclass(frozen=True)
class QuestionClassification:
    question_type: str
    strategy: str
    confidence_threshold: float
    redirect: str | None = None
    template: str | None = None
    matched_keywords: List[str] = field(default_factory=list)
    score: float = 0.0
    reasons: List[str] = field(default_factory=list)


class QuestionClassifier:
    """售前问答分类器。

    不依赖外部模型，便于在离线演示环境中稳定工作。分类逻辑使用加权关键词、
    意图短语和少量负向保护规则，输出会被后续置信度评估器继续校准。
    """

    TYPE_PRIORITY = {
        "price": 40,
        "technical": 30,
        "competitor": 20,
        "product": 10,
        "unknown": 0,
    }

    WEIGHTED_KEYWORDS: Mapping[str, Mapping[str, float]] = {
        "price": {
            "价格": 1.0,
            "报价": 1.0,
            "多少钱": 1.0,
            "费用": 0.9,
            "收费": 0.9,
            "成本": 0.8,
            "预算": 0.8,
            "套餐": 0.8,
            "折扣": 0.7,
            "商务": 0.7,
            "采购": 0.6,
            "合同": 0.6,
            "license": 0.9,
            "licence": 0.9,
            "subscription": 0.8,
            "quote": 0.9,
        },
        "competitor": {
            "竞品": 1.0,
            "对比": 0.9,
            "比较": 0.9,
            "友商": 0.9,
            "替代": 0.8,
            "相比": 0.8,
            "优势": 0.7,
            "差异": 0.7,
            "差别": 0.7,
            "同行": 0.6,
            "竞争": 0.8,
            "竞对": 1.0,
            "compare": 0.8,
            "competitor": 1.0,
        },
        "technical": {
            "架构": 1.0,
            "部署": 0.9,
            "私有化": 0.9,
            "接口": 0.9,
            "api": 0.9,
            "sdk": 0.8,
            "数据": 0.7,
            "安全": 0.9,
            "权限": 0.7,
            "加密": 0.8,
            "集成": 0.8,
            "性能": 0.8,
            "并发": 0.8,
            "延迟": 0.7,
            "容灾": 0.7,
            "日志": 0.6,
            "websocket": 0.8,
            "webrtc": 0.9,
            "rag": 0.9,
            "pinecone": 0.8,
            "redis": 0.7,
            "sqlite": 0.7,
            "fastapi": 0.7,
            "embedding": 0.8,
            "向量": 0.8,
            "嵌入": 0.7,
        },
        "product": {
            "功能": 1.0,
            "能力": 0.9,
            "怎么用": 0.9,
            "如何使用": 0.9,
            "演示": 0.9,
            "数字人": 0.9,
            "宣讲": 0.8,
            "知识库": 0.8,
            "问答": 0.8,
            "会议纪要": 0.8,
            "客户洞察": 0.8,
            "线索": 0.7,
            "离线": 0.7,
            "在线": 0.6,
            "售后": 0.7,
            "培训": 0.6,
            "实施": 0.6,
            "产品": 0.7,
            "场景": 0.6,
            "feature": 0.8,
            "demo": 0.8,
        },
    }

    QUESTION_PATTERNS: Mapping[str, Iterable[re.Pattern[str]]] = {
        "price": (
            re.compile(r"(大概|具体|一年|一个月|每年|每月).{0,8}(多少钱|价格|费用|成本|报价)"),
            re.compile(r"(收费|付费|采购|订阅|买|合同).{0,10}(方式|模式|周期|条款)"),
        ),
        "competitor": (
            re.compile(r"(和|跟|与).{1,24}(比|相比|对比|比较)"),
            re.compile(r"(为什么|凭什么).{0,16}(选|选择|不用|替代)"),
        ),
        "technical": (
            re.compile(r"(怎么|如何).{0,12}(部署|集成|接入|调用|扩容|加密|鉴权)"),
            re.compile(r"(支持|能否|可以).{0,12}(私有化|本地化|接口|api|sdk|并发|单点登录|sso)"),
        ),
        "product": (
            re.compile(r"(能|可以|支持).{0,12}(做什么|实现什么|解决什么|演示|生成|分析)"),
            re.compile(r"(适合|用于|应用).{0,12}(场景|行业|客户|团队)"),
        ),
    }

    def classify(self, question: str) -> QuestionClassification:
        normalized = self._normalize(question)
        if not normalized:
            return self._build("unknown", [], 0.0, ["问题为空或仅包含空白字符"])

        type_scores: Dict[str, float] = {question_type: 0.0 for question_type in self.WEIGHTED_KEYWORDS}
        matches: Dict[str, List[str]] = {question_type: [] for question_type in self.WEIGHTED_KEYWORDS}

        for question_type, keyword_weights in self.WEIGHTED_KEYWORDS.items():
            for keyword, weight in keyword_weights.items():
                if self._contains(normalized, keyword):
                    type_scores[question_type] += weight
                    matches[question_type].append(keyword)

        for question_type, patterns in self.QUESTION_PATTERNS.items():
            for pattern in patterns:
                if pattern.search(normalized):
                    type_scores[question_type] += 0.85
                    matches[question_type].append(pattern.pattern)

        if self._looks_like_greeting(normalized):
            return self._build("product", ["问候/开场"], 0.5, ["识别为开场寒暄，按产品助手接待"])

        best_type = max(
            type_scores,
            key=lambda item: (type_scores[item], self.TYPE_PRIORITY[item]),
        )
        best_score = type_scores[best_type]
        if best_score <= 0:
            return self._build("unknown", [], 0.15, ["未命中明确售前意图关键词"])

        normalized_score = self._normalize_score(best_score, matches[best_type])
        reasons = [
            f"命中{len(matches[best_type])}个{best_type}类特征",
            f"原始分类分={best_score:.2f}",
        ]
        return self._build(best_type, matches[best_type], normalized_score, reasons)

    def _build(
        self,
        question_type: str,
        matched_keywords: List[str],
        score: float,
        reasons: List[str],
    ) -> QuestionClassification:
        config = QUESTION_STRATEGIES[question_type]
        return QuestionClassification(
            question_type=question_type,
            strategy=str(config["strategy"]),
            confidence_threshold=float(config["confidence_threshold"]),
            redirect=config.get("redirect"),
            template=config.get("template"),
            matched_keywords=list(dict.fromkeys(matched_keywords)),
            score=round(max(0.0, min(1.0, score)), 2),
            reasons=reasons,
        )

    def _normalize(self, question: str) -> str:
        return re.sub(r"\s+", " ", question.strip().lower())

    def _contains(self, normalized: str, keyword: str) -> bool:
        keyword_lower = keyword.lower()
        if re.fullmatch(r"[a-z0-9_+-]+", keyword_lower):
            return re.search(rf"(?<![a-z0-9_+-]){re.escape(keyword_lower)}(?![a-z0-9_+-])", normalized) is not None
        return keyword_lower in normalized

    def _normalize_score(self, raw_score: float, matched_keywords: List[str]) -> float:
        diversity_bonus = min(0.18, max(0, len(set(matched_keywords)) - 1) * 0.04)
        return min(0.98, 0.42 + raw_score * 0.16 + diversity_bonus)

    def _looks_like_greeting(self, normalized: str) -> bool:
        greetings = ("你好", "您好", "hello", "hi", "在吗", "介绍一下", "先讲讲")
        return any(item in normalized for item in greetings)
