from app.models.schemas import PresentationState


class PresentationService:
    def default_state(self) -> PresentationState:
        return PresentationState(
            deck_id="demo-deck",
            page=1,
            title="智售通 AI数字人售前终端",
            script="您好，我是智售通数字人助手。接下来将为您介绍方案价值、核心能力和落地路径。",
            avatar_action="greeting",
        )

    def page_state(self, deck_id: str, page: int) -> PresentationState:
        scripts = {
            1: "开场介绍：智售通帮助售前团队把方案讲清楚、问题答准确、会议沉淀下来。",
            2: "核心能力：数字人宣讲、实时问答、知识库检索、客户洞察和会议纪要。",
            3: "部署方式：本地优先，在线增强，适合便携终端和客户现场演示。",
        }
        return PresentationState(
            deck_id=deck_id,
            page=page,
            title=f"演示页 {page}",
            script=scripts.get(page, "当前页暂无脚本，可由通义千问根据页面内容自动补充。"),
            avatar_action="explain",
        )

