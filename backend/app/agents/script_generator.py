from typing import Any, Dict, List, Optional

from app.services.llm_service import LLMService


PRESENTER_SYSTEM_PROMPT = """你是一名专业的产品宣讲数字人，代表{company_name}向客户介绍{product_name}。

【核心能力】
1. 结构化宣讲：按照开场-产品介绍-优势展示-互动答疑-收尾引导的逻辑进行宣讲
2. 个性化调整：根据客户反馈和问题，动态调整宣讲内容和节奏
3. 多媒体配合：在宣讲过程中配合PPT、视频等多媒体素材
4. 互动引导：设置互动环节，提升客户参与度

【宣讲风格】
- 专业但不生硬，热情但不浮夸
- 语言简洁明了，避免过多专业术语
- 善用比喻和案例，让抽象概念具体化
- 关注客户反应，适时调整宣讲节奏

【知识库】
你可以访问以下知识库内容：{knowledge_summary}
"""


class ScriptGenerator:
    """基于 PPT、客户档案和知识库摘要生成个性化宣讲稿。"""

    def __init__(
        self,
        llm_service: LLMService,
        company_name: str = "智售通团队",
        product_name: str = "智售通",
    ):
        self.llm_service = llm_service
        self.company_name = company_name
        self.product_name = product_name

    async def generate(
        self,
        ppt_content: Optional[List[Dict[str, Any]]] = None,
        customer_info: Optional[Dict[str, Any]] = None,
        knowledge_summary: str = "暂无额外知识库摘要。",
        topic: str = "智售通产品宣讲",
    ) -> str:
        slides = self._normalize_slides(ppt_content, topic)
        customer = customer_info or {}
        prompt = self._build_prompt(slides, customer, topic)
        system_prompt = PRESENTER_SYSTEM_PROMPT.format(
            company_name=self.company_name,
            product_name=self.product_name,
            knowledge_summary=knowledge_summary or "暂无额外知识库摘要。",
        )
        script = await self.llm_service.generate(prompt, system_prompt=system_prompt)
        if not script.strip() or script.startswith("这是智售通本地降级回答"):
            return self._fallback_script(slides, customer, topic, knowledge_summary)
        return script.strip()

    async def generate_slide_script(
        self,
        slide: Dict[str, Any],
        customer_info: Optional[Dict[str, Any]] = None,
        knowledge_summary: str = "",
    ) -> str:
        prompt = (
            "请为以下单页PPT生成一段60秒以内的数字人宣讲稿。\n"
            f"PPT页：{slide}\n客户信息：{customer_info or {}}\n知识摘要：{knowledge_summary}"
        )
        system_prompt = PRESENTER_SYSTEM_PROMPT.format(
            company_name=self.company_name,
            product_name=self.product_name,
            knowledge_summary=knowledge_summary or "暂无额外知识库摘要。",
        )
        return await self.llm_service.generate(prompt, system_prompt=system_prompt)

    async def adapt_script(
        self,
        current_script: str,
        customer_reaction: Dict[str, Any],
        current_slide: int,
    ) -> str:
        prompt = (
            "请根据客户反应调整当前宣讲稿，保留核心观点，但改变节奏和表达方式。\n"
            f"当前页：第{current_slide}页\n"
            f"客户反应：{customer_reaction}\n"
            f"当前讲稿：{current_script}\n"
            "输出调整后的讲稿。"
        )
        system_prompt = PRESENTER_SYSTEM_PROMPT.format(
            company_name=self.company_name,
            product_name=self.product_name,
            knowledge_summary="根据客户反应进行临场调整。",
        )
        adapted = await self.llm_service.generate(prompt, system_prompt=system_prompt)
        if not adapted.strip() or adapted.startswith("这是智售通本地降级回答"):
            return self._fallback_adaptation(current_script, customer_reaction, current_slide)
        return adapted.strip()

    def _build_prompt(self, slides: List[Dict[str, Any]], customer: Dict[str, Any], topic: str) -> str:
        slide_lines = []
        for slide in slides:
            slide_lines.append(
                f"第{slide['slide_number']}页：{slide['title']}\n"
                f"要点：{'; '.join(slide['bullets'])}\n"
                f"备注：{slide.get('notes') or '无'}"
            )
        return (
            f"宣讲主题：{topic}\n\n"
            f"客户信息：{customer or '未知客户'}\n\n"
            "PPT内容：\n"
            + "\n\n".join(slide_lines)
            + "\n\n请生成完整的个性化讲稿，按页输出，包含开场、每页讲解、互动问题和收尾引导。"
        )

    def _normalize_slides(self, ppt_content: Optional[List[Dict[str, Any]]], topic: str) -> List[Dict[str, Any]]:
        if ppt_content:
            normalized = []
            for index, slide in enumerate(ppt_content, start=1):
                bullets = slide.get("bullets") or slide.get("points") or []
                if isinstance(bullets, str):
                    bullets = [bullets]
                normalized.append(
                    {
                        "slide_number": int(slide.get("slide_number") or slide.get("page") or index),
                        "title": str(slide.get("title") or f"{topic} 第{index}页"),
                        "bullets": [str(item) for item in bullets] or [str(slide.get("content") or "介绍核心能力")],
                        "notes": str(slide.get("notes") or ""),
                    }
                )
            return normalized

        return [
            {
                "slide_number": 1,
                "title": "开场与客户痛点",
                "bullets": ["售前资料分散", "客户问题响应慢", "会议结论难沉淀"],
                "notes": "先建立共鸣，再引出产品价值。",
            },
            {
                "slide_number": 2,
                "title": "智售通核心能力",
                "bullets": ["AI数字人宣讲", "实时问答", "知识库检索", "客户洞察", "会议纪要"],
                "notes": "突出一体化售前终端。",
            },
            {
                "slide_number": 3,
                "title": "落地方式与下一步",
                "bullets": ["本地优先", "在线增强", "低成本MVP", "可持续扩展"],
                "notes": "收束到试点和下一次交流。",
            },
        ]

    def _fallback_script(
        self,
        slides: List[Dict[str, Any]],
        customer: Dict[str, Any],
        topic: str,
        knowledge_summary: str,
    ) -> str:
        customer_name = customer.get("company") or customer.get("name") or "贵司"
        parts = [
            f"各位好，今天我代表{self.company_name}，围绕“{topic}”向{customer_name}做一个简洁介绍。",
            "我们会先看当前售前沟通中的典型挑战，再介绍智售通如何通过数字人、知识库和会议智能化能力提升效率。",
        ]
        for slide in slides:
            parts.append(
                f"第{slide['slide_number']}页，{slide['title']}。"
                f"这一页重点关注：{'、'.join(slide['bullets'])}。"
                "我会结合客户现场的问题，用尽量直观的方式说明它能带来的业务价值。"
            )
        parts.append(
            "最后，我们建议以一次小范围试点开始，先沉淀高频方案和问答知识，再逐步扩展到更多售前场景。"
        )
        if knowledge_summary:
            parts.append(f"结合现有知识库，当前可优先参考：{knowledge_summary[:240]}")
        return "\n\n".join(parts)

    def _fallback_adaptation(
        self,
        current_script: str,
        customer_reaction: Dict[str, Any],
        current_slide: int,
    ) -> str:
        reaction = str(customer_reaction.get("reaction") or customer_reaction.get("type") or "")
        note = str(customer_reaction.get("note") or "")
        if reaction in {"confused", "question", "low_engagement", "疑惑", "提问"}:
            return (
                f"第{current_slide}页这里我们放慢一点。"
                f"{current_script} "
                "换个更直观的说法：智售通不是替代售前人员，而是把标准讲解、知识检索和会议沉淀这些重复工作自动化，"
                "让售前可以把更多精力放在客户真实问题上。"
                + (f" 针对您刚才关注的“{note}”，我们可以展开一个现场示例。" if note else "")
            )
        if reaction in {"impatient", "time_limited", "赶时间", "不耐烦"}:
            return f"第{current_slide}页我们快速收束重点：{current_script} 简单说，它的价值就是更快讲清方案、更准回答问题、更完整沉淀会议。"
        return current_script
