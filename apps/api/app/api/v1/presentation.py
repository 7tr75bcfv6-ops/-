from fastapi import APIRouter

from app.models.schemas import PresentationState
from app.modules.presentation.service import PresentationService


router = APIRouter(prefix="/presentation", tags=["presentation"])


@router.get("/default", response_model=PresentationState)
async def default_presentation() -> PresentationState:
    return PresentationService().default_state()


@router.post("/{deck_id}/page/{page}", response_model=PresentationState)
async def set_page(deck_id: str, page: int) -> PresentationState:
    return PresentationService().page_state(deck_id, page)

