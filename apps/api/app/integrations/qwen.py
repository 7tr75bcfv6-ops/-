import httpx

from app.core.config import Settings


class QwenClient:
    def __init__(self, settings: Settings):
        self.settings = settings

    async def complete(self, system_prompt: str, user_prompt: str) -> str:
        if self.settings.offline_mode or not self.settings.qwen_api_key:
            return self._mock_answer(user_prompt)

        payload = {
            "model": self.settings.qwen_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.4,
        }
        headers = {"Authorization": f"Bearer {self.settings.qwen_api_key}"}

        try:
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.post(
                    f"{self.settings.qwen_base_url.rstrip('/')}/chat/completions",
                    json=payload,
                    headers=headers,
                )
                response.raise_for_status()
                data = response.json()
                return data["choices"][0]["message"]["content"]
        except Exception:
            return self._mock_answer(user_prompt)

    def _mock_answer(self, prompt: str) -> str:
        return (
            "这是智售通的本地降级回答：已根据当前问题、知识库片段和售前场景生成建议。"
            "在接入通义千问 API 后，这里会替换为真实模型输出。"
            f" 当前问题摘要：{prompt[:120]}"
        )

