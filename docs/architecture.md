# 智售通技术架构

## 架构图

```text
[Touch Screen / Browser]
        |
        v
[React TS Frontend]
  | PPT Viewer | Chat UI | Live2D Canvas | Mic/Speaker | Insights |
        | REST / WebSocket / WebRTC Signaling
        v
[FastAPI Backend Gateway]
  | session | auth-lite | rate-limit | task orchestration |
        |
        +--> [Presentation Module] --> PPT pages + script + local files
        +--> [Speech Module] -------> Xunfei ASR/TTS online, browser fallback offline
        +--> [QA/RAG Module] -------> SQLite local KB + Pinecone online vector search
        +--> [LLM Module] ----------> Tongyi Qianwen API
        +--> [Avatar Module] -------> Live2D actions + lip sync + WebRTC state
        +--> [Meeting Module] ------> transcript -> summary -> actions
        +--> [Insight Module] ------> customer profile + pain points + lead score
        |
        +--> [SQLite Local DB]
        +--> [Redis Cache / PubSub]
        +--> [Pinecone Free Tier]
```

## 核心模块

- `presentation`：PPT 页码、宣讲脚本、字幕和演示状态。
- `avatar`：Live2D 表情、动作、口型与 WebRTC 信令状态。
- `qa`：实时问答编排、上下文构造、流式输出。
- `rag`：知识库切分、embedding 边界、本地/在线检索。
- `speech`：讯飞 ASR/TTS 适配与离线降级。
- `insight`：客户画像、痛点、预算、竞品、意向等级和跟进建议。
- `meeting`：会议转写、摘要、待办、风险点和导出。

## 数据流

### AI 宣讲

前端选择 PPT -> FastAPI 读取页码脚本 -> 通义千问生成讲稿补充 -> 讯飞 TTS 输出语音 -> Live2D 根据音频能量/音素驱动口型 -> WebSocket 同步字幕与动作。

### 实时问答

用户语音/文本输入 -> ASR 或文本直传 -> QA 模块改写问题 -> RAG 先查 SQLite 本地缓存，在线时补查 Pinecone -> 通义千问生成答案 -> 流式返回前端 -> TTS + Live2D 播报。

### 知识库

上传 PPT/PDF/Word -> 文本抽取与切分 -> 生成 embedding -> 写 SQLite 元数据和本地缓存 -> 在线时同步 Pinecone；离线时只走 SQLite/BM25/本地缓存。

### 客户洞察

会议对话、问答记录、客户资料进入 SQLite -> insight 模块提取行业、角色、痛点、预算、竞品、意向等级 -> 输出售前建议和下一步动作。

### 会议纪要

录音分段 -> 讯飞转写 -> 通义千问摘要 -> 生成纪要、待办、风险点、客户关注点 -> 存 SQLite 并支持导出 Markdown/DOCX。

## 默认降级策略

- 在线：启用 Pinecone、通义千问、讯飞，获得最佳问答、语音和纪要质量。
- 离线：保留 PPT 宣讲、Live2D 基础动作、本地 SQLite 检索、历史问答缓存；语音和生成能力降级为浏览器输入、预置话术和缓存答案。
- 预算：每日调用上限、缓存命中优先、演示素材预生成，避免现场演示反复消耗 API。

