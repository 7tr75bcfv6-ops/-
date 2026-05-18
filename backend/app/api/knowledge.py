from typing import Optional

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.dependencies import get_current_user, get_db, get_optional_user, get_rag_service
from app.models.account import User
from app.models.knowledge import KnowledgeCreate, KnowledgeRead, KnowledgeSearchResult, KnowledgeUploadResponse
from app.services.rag_service import RAGService


router = APIRouter(prefix="/knowledge", tags=["Knowledge"])


@router.get("/search", response_model=list[KnowledgeSearchResult])
async def search_knowledge(
    q: str,
    user: Optional[User] = Depends(get_optional_user),
    rag_service: RAGService = Depends(get_rag_service),
    settings: Settings = Depends(get_settings),
) -> list[KnowledgeSearchResult]:
    try:
        return await rag_service.search(q, k=settings.RAG_TOP_K, tenant_id=user.tenant_id if user else None)
    except TypeError:
        return await rag_service.search(q, k=settings.RAG_TOP_K)


@router.post("/upload", response_model=KnowledgeUploadResponse)
async def upload_knowledge(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    rag_service: RAGService = Depends(get_rag_service),
) -> KnowledgeUploadResponse:
    return await rag_service.upload(file, tenant_id=user.tenant_id)


@router.post("", response_model=KnowledgeRead)
async def create_knowledge(
    payload: KnowledgeCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    rag_service: RAGService = Depends(get_rag_service),
) -> KnowledgeRead:
    await rag_service.add_document(
        payload.content,
        metadata={
            "title": payload.title,
            "tenant_id": user.tenant_id,
            "source_type": payload.source_type,
        },
    )
    document = rag_service.latest_document()
    if document is None:
        document = rag_service.create_document(
            title=payload.title,
            content=payload.content,
            source_type=payload.source_type,
            tenant_id=user.tenant_id,
        )
    db.refresh(document)
    return KnowledgeRead.model_validate(document)
