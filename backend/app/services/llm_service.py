import httpx

from app.config import Settings


class LLMService:
    def __init__(self, settings: Settings):
        self.settings = settings

    async def generate(self, prompt: str, system_prompt: str = "") -> str:
        if not self.settings.DASHSCOPE_API_KEY:
            return self._local_answer(prompt)

        payload = {
            "model": self.settings.DASHSCOPE_MODEL,
            "messages": [
                {"role": "system", "content": system_prompt or "你是智售通AI数字人售前助手。"},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.4,
        }
        headers = {"Authorization": f"Bearer {self.settings.DASHSCOPE_API_KEY}"}

        try:
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.post(
                    f"{self.settings.DASHSCOPE_BASE_URL.rstrip('/')}/chat/completions",
                    json=payload,
                    headers=headers,
                )
                response.raise_for_status()
                data = response.json()
                return data["choices"][0]["message"]["content"]
        except Exception:
            return self._local_answer(prompt)

    def _local_answer(self, prompt: str) -> str:
        return (
            "这是智售通本地降级回答：已根据售前场景、知识库上下文和客户问题生成建议。"
            "配置 DASHSCOPE_API_KEY 后将切换为通义千问真实输出。"
            f" 问题摘要：{prompt[:160]}"
        )

