from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.models.schemas import MeetingResponse, MeetingStartRequest, MeetingSummary
from app.modules.meeting.service import MeetingService
from app.repositories.database import get_db


router = APIRouter(prefix="/meeting", tags=["meeting"])


@router.post("/start", response_model=MeetingResponse)
async def start_meeting(
    request: MeetingStartRequest,
    db: Session = Depends(get_db),
) -> MeetingResponse:
    meeting = MeetingService(db).start(request)
    return MeetingResponse(meeting_id=meeting.id, status=meeting.status, title=meeting.title)


@router.post("/{meeting_id}/stop", response_model=MeetingResponse)
async def stop_meeting(meeting_id: str, db: Session = Depends(get_db)) -> MeetingResponse:
    meeting = MeetingService(db).stop(meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="meeting not found")
    return MeetingResponse(meeting_id=meeting.id, status=meeting.status, title=meeting.title)


@router.post("/{meeting_id}/summary", response_model=MeetingSummary)
async def summarize_meeting(meeting_id: str, db: Session = Depends(get_db)) -> MeetingSummary:
    summary = MeetingService(db).summarize(meeting_id)
    if not summary:
        raise HTTPException(status_code=404, detail="meeting not found")
    return summary

