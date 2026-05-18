from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional

from app.models.customer import Customer
from app.models.narration import NarrationPlanDocument, NarrationSegment, PresentationDeck
from app.services.llm_service import LLMService


class NarrationService:
    """Generate structured, reviewable presenter narration plans."""

    def __init__(self, llm_service: LLMService):
        self.llm_service = llm_service

    async def generate_plan(
        self,
        *,
        deck: PresentationDeck,
        customer: Optional[Customer],
        voice_style_id: str,
    ) -> NarrationPlanDocument:
        slides = self._slides(deck)
        fallback = self._fallback_plan(deck, slides, customer, voice_style_id)
        prompt = self._prompt(deck, slides, customer, voice_style_id)
        system_prompt = (
            "你是资深B2B售前专家和数字人导演。"
            "请把PPT内容改写为正式、结构化、有语感的中文宣讲方案，"
            "避免逐字念稿，必须输出严格JSON。"
        )
        raw = await self.llm_service.generate(prompt, system_prompt=system_prompt)
        parsed = self._parse_json(raw)
        if not parsed:
            return fallback
        try:
            return NarrationPlanDocument.model_validate(
                {
                    "opening": parsed.get("opening") or fallback.opening,
                    "closing": parsed.get("closing") or fallback.closing,
                    "segments": parsed.get("segments") or [segment.model_dump() for segment in fallback.segments],
                    "generated_by": "dashscope",
                }
            )
        except Exception:
            return fallback

    def _prompt(
        self,
        deck: PresentationDeck,
        slides: List[Dict[str, Any]],
        customer: Optional[Customer],
        voice_style_id: str,
    ) -> str:
        customer_text = "未知客户"
        if customer:
            customer_text = (
                f"{customer.company}，行业：{customer.industry or '未填写'}，"
                f"联系人：{customer.contact_name or customer.name}，阶段：{customer.stage}，"
                f"需求摘要：{customer.demand_summary or customer.notes or '暂无'}"
            )
        slide_lines = []
        for slide in slides:
            slide_lines.append(
                f"第{slide.get('index')}页：{slide.get('notes') or slide.get('title') or deck.title}"
            )
        return (
            f"客户：{customer_text}\n"
            f"PPT标题：{deck.title}\n"
            f"播报风格：{voice_style_id}\n"
            "PPT页面：\n"
            + "\n".join(slide_lines)
            + "\n\n请输出JSON，结构如下："
            '{"opening":"开场白","closing":"收尾引导","segments":[{"id":"seg-1","index":1,'
            '"slide_index":1,"title":"页面标题","script":"正式宣讲话术","transition":"转场承接",'
            '"emphasis":["重点1"],"interaction_question":"互动问题","duration_seconds":45,'
            '"avatar_action":"speaking","cues":[{"type":"emphasis","offset_seconds":8,"text":"重点提示","intensity":"strong"}]}]}'
        )

    def _fallback_plan(
        self,
        deck: PresentationDeck,
        slides: List[Dict[str, Any]],
        customer: Optional[Customer],
        voice_style_id: str,
    ) -> NarrationPlanDocument:
        customer_name = customer.company if customer else "贵司"
        opening = (
            f"各位好，今天我们围绕《{deck.title}》做一次正式但高效的方案沟通。"
            f"我会结合{customer_name}当前关注点，先讲业务价值，再讲落地路径，最后预留问题确认下一步。"
        )
        segments: List[NarrationSegment] = []
        for index, slide in enumerate(slides, start=1):
            note = str(slide.get("notes") or "").strip()
            title = self._slide_title(note, deck.title, index)
            script = (
                f"这一页我们重点看「{title}」。"
                f"{self._polish_note(note, deck.title, index)} "
                "这里不只是展示功能清单，更重要的是帮助客户把问题、场景和可执行的售前动作连接起来。"
                "如果现场时间有限，我们可以把这一页收束为三点：现状挑战、方案价值、落地动作。"
            )
            segments.append(
                NarrationSegment(
                    id=f"seg-{index}",
                    index=index,
                    slide_index=int(slide.get("index") or index),
                    title=title,
                    script=script,
                    transition="接下来我们把视角推进到下一项关键能力。" if index < len(slides) else "最后我们收束到落地建议。",
                    emphasis=["业务价值", "落地路径", "风险控制"],
                    interaction_question="这一页里，您最希望我们现场展开的是业务价值、技术实现，还是交付周期？",
                    duration_seconds=max(30, int(slide.get("duration") or 45)),
                    avatar_action="speaking",
                    cues=[
                        {"type": "pause", "offset_seconds": 10, "text": "停顿观察客户反应", "intensity": "normal"},
                        {"type": "emphasis", "offset_seconds": 18, "text": "强调价值与落地动作", "intensity": "strong"},
                    ],
                )
            )
        closing = (
            "以上就是本轮方案宣讲。建议下一步围绕客户最关注的场景做一次小范围试点，"
            "把PPT讲解、知识库问答、专家支援和会后纪要串成完整闭环。"
        )
        return NarrationPlanDocument(
            opening=opening,
            closing=closing,
            segments=segments,
            generated_by=f"fallback:{voice_style_id}",
        )

    def _slides(self, deck: PresentationDeck) -> List[Dict[str, Any]]:
        try:
            slides = json.loads(deck.slides_json)
        except json.JSONDecodeError:
            slides = []
        return slides if isinstance(slides, list) and slides else []

    def _parse_json(self, raw: str) -> Optional[Dict[str, Any]]:
        if not raw or raw.startswith("这是智售通本地降级回答"):
            return None
        candidates = [raw]
        match = re.search(r"\{.*\}", raw, flags=re.S)
        if match:
            candidates.append(match.group(0))
        for candidate in candidates:
            try:
                parsed = json.loads(candidate)
            except json.JSONDecodeError:
                continue
            if isinstance(parsed, dict):
                return parsed
        return None

    def _slide_title(self, note: str, fallback_title: str, index: int) -> str:
        if note:
            clean = re.sub(r"\s+", " ", note).strip("。 ")
            return clean[:28] or f"{fallback_title} 第{index}页"
        return f"{fallback_title} 第{index}页"

    def _polish_note(self, note: str, deck_title: str, index: int) -> str:
        clean = re.sub(r"\s+", " ", note).strip()
        if clean:
            return clean.rstrip("。") + "。"
        return f"当前页面属于《{deck_title}》的第{index}个部分，需要结合画面介绍核心信息。"
