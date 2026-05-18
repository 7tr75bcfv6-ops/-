from fastapi import APIRouter, Depends

from app.dependencies import get_analytics_service
from app.dependencies import get_current_user
from app.models.account import User
from app.models.session import AnalyticsResponse
from app.services.analytics_service import AnalyticsService


router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/overview", response_model=AnalyticsResponse)
async def analytics_overview(
    user: User = Depends(get_current_user),
    analytics_service: AnalyticsService = Depends(get_analytics_service),
) -> AnalyticsResponse:
    return analytics_service.overview(tenant_id=user.tenant_id)
