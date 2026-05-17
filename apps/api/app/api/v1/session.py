from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.modules.avatar.service import AvatarService


router = APIRouter(tags=["session"])


@router.websocket("/session/{session_id}")
async def session_socket(websocket: WebSocket, session_id: str) -> None:
    await websocket.accept()
    await websocket.send_json(
        {
            "type": "session_ready",
            "session_id": session_id,
            "message": "智售通会话已连接",
        }
    )
    avatar = AvatarService()
    try:
        while True:
            payload = await websocket.receive_json()
            text = str(payload.get("text", ""))
            await websocket.send_json(
                {
                    "type": "avatar_state",
                    "session_id": session_id,
                    "state": avatar.state_for_text(text),
                }
            )
    except WebSocketDisconnect:
        return

