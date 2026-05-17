from uuid import uuid4


def new_session_id(prefix: str = "session") -> str:
    return f"{prefix}-{uuid4().hex[:12]}"

