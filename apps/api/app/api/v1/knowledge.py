from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.integrations.pinecone import PineconeClient
from app.models.entities import Document, KnowledgeChunk
from app.models.schemas import DocumentUploadResponse
from app.modules.rag.service import RagService
from app.repositories.database import get_db


router = APIRouter(prefix="/kb", tags=["knowledge-base"])


@router.post("/documents", response_model=DocumentUploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> DocumentUploadResponse:
    settings.uploads_path.mkdir(parents=True, exist_ok=True)
    safe_name = Path(file.filename or "document.txt").name
    storage_path = settings.uploads_path / f"{uuid4().hex}_{safe_name}"
    content = await file.read()
    storage_path.write_bytes(content)

    text = content.decode("utf-8", errors="ignore").strip()
    if not text:
        text = f"{safe_name}\n该文件已上传，后续可接入 PPT/PDF/Word 文本抽取器。"

    document = Document(title=safe_name, source_type="upload", storage_path=str(storage_path))
    db.add(document)
    db.flush()

    rag = RagService(settings, db)
    chunks = rag.chunk_text(text)
    for index, chunk in enumerate(chunks):
        db.add(
            KnowledgeChunk(
                document_id=document.id,
                content=chunk,
                chunk_index=index,
                vector_id=f"local-{document.id}-{index}",
            )
        )

    document.sync_status = await PineconeClient(settings).upsert_chunks(document.id, chunks)
    db.commit()
    db.refresh(document)

    return DocumentUploadResponse(
        document_id=document.id,
        title=document.title,
        chunks=len(chunks),
        sync_status=document.sync_status,
    )

