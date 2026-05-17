# 智售通 AI数字人售前终端

智售通是面向 B2B 信息化项目的便携式 AI 数字人售前终端。当前仓库实现了 MVP 工程骨架：React + TypeScript 触摸前端、Python FastAPI 后端、本地 SQLite、Redis 缓存、Pinecone/通义千问/讯飞的可替换集成边界，以及 Live2D + WebRTC 的前端接入位。

## 快速启动

```bash
cp .env.example .env

# 后端
cd apps/api
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 前端
cd ../web
npm install
npm run dev
```

也可以先启动 Redis：

```bash
docker compose up redis
```

## 目录结构

```text
apps/
  web/                         # React + TypeScript + Vite
  api/                         # Python FastAPI
data/
  sqlite/                      # 本地数据库
  uploads/                     # PPT、文档、录音
  cache/                       # 离线检索索引与生成缓存
docs/
  architecture.md              # 技术架构与数据流
scripts/
  bootstrap.py                 # 初始化本地目录和 SQLite
```

## MVP 能力

- AI 数字人宣讲 PPT：页面状态、讲稿、字幕和数字人动作同步。
- 实时问答：文本/语音输入，RAG 检索，流式回答，TTS 播报边界。
- 知识库检索：SQLite 本地元数据 + Pinecone 在线向量检索接口。
- 客户洞察：从问答和会议内容生成痛点、预算、商机评分和跟进建议。
- 会议纪要：会议生命周期、摘要、待办和风险点输出。
- 离线/在线混合：离线保留演示、本地检索和缓存答案；在线启用云模型、语音和向量库。

## 成本控制

默认配置优先使用免费/开源组件：SQLite、Redis OSS、React、FastAPI、Live2D Web 接入边界。通义千问、讯飞、Pinecone 均通过适配层封装，并通过每日预算、缓存和降级策略控制 MVP 月成本在 1000 元以内。

