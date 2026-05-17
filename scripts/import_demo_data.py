import sqlite3
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data/sqlite/zhishoutong.db"


SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  source_type TEXT NOT NULL,
  storage_path TEXT,
  sync_status TEXT NOT NULL,
  created_at DATETIME
);

CREATE TABLE IF NOT EXISTS chunks (
  id TEXT PRIMARY KEY,
  document_id TEXT NOT NULL,
  content TEXT NOT NULL,
  chunk_index INTEGER NOT NULL,
  vector_id TEXT,
  created_at DATETIME
);
"""


def main() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.executescript(SCHEMA)
    connection.execute(
        """
        INSERT OR REPLACE INTO documents
        (id, title, source_type, storage_path, sync_status, created_at)
        VALUES (?, ?, ?, ?, ?, datetime('now'))
        """,
        ("demo-doc", "智售通MVP方案", "demo", None, "local_only"),
    )
    connection.execute(
        """
        INSERT OR REPLACE INTO chunks
        (id, document_id, content, chunk_index, vector_id, created_at)
        VALUES (?, ?, ?, ?, ?, datetime('now'))
        """,
        (
            "demo-chunk-1",
            "demo-doc",
            "智售通支持离线/在线混合模式：离线保留PPT宣讲、本地知识检索和历史问答缓存，在线启用通义千问、讯飞语音和Pinecone向量检索。",
            0,
            "local-demo-doc-0",
        ),
    )
    connection.commit()
    connection.close()
    print(f"演示知识已写入 {DB_PATH}")


if __name__ == "__main__":
    main()
