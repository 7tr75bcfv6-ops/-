from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.dependencies import get_current_user, get_db
from app.models.account import User
from app.models.session import Session as VisitSession
from app.models.support import SupportRoom, SupportRoomCreate, SupportRoomRead, SupportRoomUpdate


router = APIRouter(prefix="/support", tags=["Support"])
websocket_router = APIRouter(tags=["Support WebSocket"])


@router.get("/rooms", response_model=list[SupportRoomRead])
async def list_rooms(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SupportRoomRead]:
    rooms = db.scalars(
        select(SupportRoom)
        .where(SupportRoom.tenant_id == user.tenant_id)
        .order_by(SupportRoom.updated_at.desc())
        .limit(100)
    ).all()
    return [SupportRoomRead.model_validate(room) for room in rooms]


@router.post("/rooms", response_model=SupportRoomRead)
async def create_room(
    payload: SupportRoomCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SupportRoomRead:
    visit = db.get(VisitSession, payload.session_id)
    if visit is None or visit.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="会话不存在。")
    room = SupportRoom(
        tenant_id=user.tenant_id,
        session_id=visit.id,
        customer_id=visit.customer_id,
        requester_id=user.id,
        expert_id=payload.expert_id,
        topic=payload.topic,
        question=payload.question,
        priority=payload.priority,
        status="waiting",
        ice_servers_json=settings.WEBRTC_ICE_SERVERS,
    )
    db.add(room)
    db.commit()
    db.refresh(room)
    return SupportRoomRead.model_validate(room)


@router.patch("/rooms/{room_id}", response_model=SupportRoomRead)
async def update_room(
    room_id: str,
    payload: SupportRoomUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SupportRoomRead:
    room = _room_or_404(db, room_id, user.tenant_id)
    room.status = payload.status
    if payload.status in {"connected", "in_call"} and room.started_at is None:
        room.started_at = datetime.utcnow()
    if payload.status in {"ended", "failed", "closed"}:
        room.ended_at = datetime.utcnow()
    db.commit()
    db.refresh(room)
    return SupportRoomRead.model_validate(room)


@router.get("/ice")
async def ice_servers(settings: Settings = Depends(get_settings)) -> dict[str, Any]:
    try:
        servers = json.loads(settings.WEBRTC_ICE_SERVERS)
    except json.JSONDecodeError:
        servers = []
    return {"ice_servers": servers}


class SupportSignalingHub:
    def __init__(self) -> None:
        self.rooms: dict[str, list[WebSocket]] = {}

    async def connect(self, room_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self.rooms.setdefault(room_id, []).append(websocket)
        await self.broadcast(room_id, {"type": "peer-joined"}, sender=websocket)

    async def disconnect(self, room_id: str, websocket: WebSocket) -> None:
        peers = self.rooms.get(room_id, [])
        if websocket in peers:
            peers.remove(websocket)
        if not peers:
            self.rooms.pop(room_id, None)
        else:
            await self.broadcast(room_id, {"type": "peer-left"}, sender=websocket)

    async def broadcast(self, room_id: str, payload: dict[str, Any], sender: Optional[WebSocket] = None) -> None:
        for peer in list(self.rooms.get(room_id, [])):
            if peer is sender:
                continue
            await peer.send_json(payload)


hub = SupportSignalingHub()


@websocket_router.websocket("/ws/support/{room_id}")
async def support_websocket(room_id: str, websocket: WebSocket) -> None:
    await hub.connect(room_id, websocket)
    try:
        await websocket.send_json({"type": "connected", "room_id": room_id})
        while True:
            payload = await websocket.receive_json()
            await hub.broadcast(room_id, payload, sender=websocket)
    except WebSocketDisconnect:
        await hub.disconnect(room_id, websocket)


def _room_or_404(db: Session, room_id: str, tenant_id: str) -> SupportRoom:
    room = db.get(SupportRoom, room_id)
    if room is None or room.tenant_id != tenant_id:
        raise HTTPException(status_code=404, detail="支援房间不存在。")
    return room
