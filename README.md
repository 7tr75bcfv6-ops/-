# 智售通 AI数字人售前终端

智售通是面向 B2B 信息化项目的便携式 AI 数字人售前终端。当前仓库实现了 MVP 工程骨架：React + TypeScript 触摸前端、Python FastAPI 后端、本地 SQLite、Redis 缓存、Pinecone/通义千问/讯飞的可替换集成边界，以及 Live2D + WebRTC 的前端接入位。

## 快速启动

```bash
cp .env.example .env

# 后端
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 前端
cd ../frontend
npm install
npm run dev
```

也可以先启动 Redis：

```bash
docker compose up redis
```

## 目录结构

```text
frontend/                      # 正式 React + TypeScript + Vite 前端
apps/web/                      # 同步维护的 Web 前端入口
backend/                       # Python FastAPI
backend/data/                  # SQLite、上传文件、媒体与备份
docs/
  architecture.md              # 技术架构与数据流
```

## MVP 能力

- AI 数字人宣讲 PPT：页面状态、讲稿、字幕和数字人动作同步。
- 实时问答：文本/语音输入，RAG 检索，流式回答，TTS 播报边界。
- 知识库检索：SQLite 本地元数据 + Pinecone 在线向量检索接口。
- 客户洞察：从问答和会议内容生成痛点、预算、商机评分和跟进建议。
- 会议纪要：会议生命周期、摘要、待办和风险点输出。
- 离线/在线混合：离线保留演示、本地检索和缓存答案；在线启用云模型、语音和向量库。
- SaaS 化工作流：开放注册团队、账号登录、客户池、拜访会话、套餐订阅、支付宝沙箱/模拟支付和 WebRTC 音视频支援。
- 商用宣讲闭环：上传 PPT 后生成结构化宣讲方案，审稿批准后渲染数字人资产，支持多语音风格、问答打断、断点恢复和会后纪要。

## 数据保护

MVP 默认继续使用 SQLite。上线后不要把数据库放进代码目录随意覆盖，而是使用 Docker volume 或固定数据目录保存 `zhishoutong.db`、上传文件和媒体文件。后端启动迁移前会把现有 SQLite 复制到 `DB_BACKUP_DIR`，升级失败时可以用备份文件恢复；后续多用户高并发再迁移 PostgreSQL。

## 成本控制

默认配置优先使用免费/开源组件：SQLite、Redis OSS、React、FastAPI、Live2D Web 接入边界。通义千问、讯飞、Pinecone 均通过适配层封装，并通过每日预算、缓存和降级策略控制 MVP 月成本在 1000 元以内。
