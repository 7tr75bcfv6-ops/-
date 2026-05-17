from typing import Union


class AvatarService:
    def state_for_text(self, text: str) -> dict[str, Union[str, float]]:
        if "风险" in text or "问题" in text:
            expression = "thinking"
        elif "欢迎" in text or "您好" in text:
            expression = "smile"
        else:
            expression = "neutral"

        return {
            "model": "live2d-default",
            "expression": expression,
            "motion": "talk",
            "mouth_open": min(1.0, max(0.2, len(text) / 200)),
        }
