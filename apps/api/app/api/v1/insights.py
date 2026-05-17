from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.models.schemas import InsightResponse
from app.modules.insight.service import InsightService
from app.repositories.database import get_db


router = APIRouter(prefix="/insights", tags=["insights"])


@router.get("/{customer_id}", response_model=InsightResponse)
async def get_insight(customer_id: str, db: Session = Depends(get_db)) -> InsightResponse:
    return InsightService(db).get_or_create(customer_id)

