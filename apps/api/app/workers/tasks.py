from dataclasses import dataclass


@dataclass(frozen=True)
class BackgroundTaskSpec:
    name: str
    description: str


TASKS = [
    BackgroundTaskSpec("sync_pinecone", "在线时将本地知识库 chunk 同步到 Pinecone"),
    BackgroundTaskSpec("build_meeting_summary", "会议结束后生成摘要、待办和风险点"),
    BackgroundTaskSpec("prewarm_demo_cache", "演示前预生成高频问题回答和 TTS"),
]

