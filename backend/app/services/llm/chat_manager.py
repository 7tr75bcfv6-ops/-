from __future__ import annotations

import time
from collections import OrderedDict
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field
from typing import Literal
from uuid import uuid4

from .dashscope_client import ChatMessage, ChatResult, DashScopeClient, TokenUsage

ConversationRole = Literal["system", "user", "assistant"]


@dataclass
class ConversationTurn:
    role: ConversationRole
    content: str
    created_at: float = field(default_factory=time.time)

    def to_message(self) -> dict[str, str]:
        return {"role": self.role, "content": self.content}


@dataclass
class ConversationState:
    session_id: str
    system_prompt: str | None = None
    turns: list[ConversationTurn] = field(default_factory=list)
    total_usage: TokenUsage = field(default_factory=TokenUsage)
    total_cost_cny: float = 0.0
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)

    def append(self, role: ConversationRole, content: str) -> None:
        self.turns.append(ConversationTurn(role=role, content=content))
        self.updated_at = time.time()

    def history_messages(self, max_turns: int) -> list[dict[str, str]]:
        visible_turns = self.turns[-max_turns:] if max_turns > 0 else self.turns
        return [turn.to_message() for turn in visible_turns if turn.role != "system"]

    def add_usage(self, usage: TokenUsage, cost_cny: float) -> None:
        self.total_usage.input_tokens += usage.input_tokens
        self.total_usage.output_tokens += usage.output_tokens
        self.total_usage.total_tokens += usage.total_tokens
        self.total_cost_cny = round(self.total_cost_cny + cost_cny, 6)
        self.updated_at = time.time()


@dataclass
class ManagedChatResult:
    session_id: str
    answer: str
    usage: TokenUsage
    cost_cny: float
    total_usage: TokenUsage
    total_cost_cny: float
    request_id: str | None = None


class ChatManager:
    """In-memory multi-turn conversation manager for DashScope chat."""

    def __init__(
        self,
        client: DashScopeClient,
        *,
        default_system_prompt: str | None = "你是智售通AI数字人售前助手，请用专业、简洁、友好的中文回答。",
        max_history_turns: int = 20,
        max_sessions: int = 1000,
    ):
        self.client = client
        self.default_system_prompt = default_system_prompt
        self.max_history_turns = max_history_turns
        self.max_sessions = max_sessions
        self._sessions: OrderedDict[str, ConversationState] = OrderedDict()

    def create_session(self, system_prompt: str | None = None, session_id: str | None = None) -> ConversationState:
        sid = session_id or uuid4().hex
        session = ConversationState(session_id=sid, system_prompt=system_prompt or self.default_system_prompt)
        self._sessions[sid] = session
        self._evict_if_needed()
        return session

    def get_session(self, session_id: str) -> ConversationState | None:
        session = self._sessions.get(session_id)
        if session:
            self._sessions.move_to_end(session_id)
        return session

    def get_or_create_session(
        self,
        session_id: str | None = None,
        system_prompt: str | None = None,
    ) -> ConversationState:
        if session_id:
            existing = self.get_session(session_id)
            if existing:
                if system_prompt and not existing.system_prompt:
                    existing.system_prompt = system_prompt
                return existing
        return self.create_session(system_prompt=system_prompt, session_id=session_id)

    def reset_session(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)

    def append_history(
        self,
        session_id: str,
        messages: Sequence[dict[str, str] | ChatMessage],
        *,
        system_prompt: str | None = None,
    ) -> ConversationState:
        session = self.get_or_create_session(session_id, system_prompt=system_prompt)
        for message in messages:
            if isinstance(message, ChatMessage):
                role = message.role
                content = message.content
            else:
                role = message.get("role")
                content = message.get("content", "")
            if role in {"system", "user", "assistant"} and content:
                if role == "system":
                    session.system_prompt = content
                else:
                    session.append(role, content)
        return session

    async def ask(
        self,
        prompt: str,
        *,
        session_id: str | None = None,
        system_prompt: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> ManagedChatResult:
        session = self.get_or_create_session(session_id=session_id, system_prompt=system_prompt)
        history = session.history_messages(self.max_history_turns)
        result = await self.client.chat(
            prompt=prompt,
            system_prompt=system_prompt or session.system_prompt,
            history=history,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=False,
        )
        if not isinstance(result, ChatResult):
            raise RuntimeError("Unexpected streaming result in ChatManager.ask.")

        session.append("user", prompt)
        session.append("assistant", result.content)
        session.add_usage(result.usage, result.cost_cny)

        return ManagedChatResult(
            session_id=session.session_id,
            answer=result.content,
            usage=result.usage,
            cost_cny=result.cost_cny,
            total_usage=session.total_usage,
            total_cost_cny=session.total_cost_cny,
            request_id=result.request_id,
        )

    async def ask_stream(
        self,
        prompt: str,
        *,
        session_id: str | None = None,
        system_prompt: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> AsyncIterator[str]:
        session = self.get_or_create_session(session_id=session_id, system_prompt=system_prompt)
        history = session.history_messages(self.max_history_turns)
        chunks: list[str] = []

        stream = await self.client.chat(
            prompt=prompt,
            system_prompt=system_prompt or session.system_prompt,
            history=history,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
        )
        async for chunk in stream:
            chunks.append(chunk)
            yield chunk

        answer = "".join(chunks)
        session.append("user", prompt)
        session.append("assistant", answer)

        input_tokens = self.client.count_tokens(
            " ".join([message["content"] for message in history] + [prompt, session.system_prompt or ""])
        )
        output_tokens = self.client.count_tokens(answer)
        usage = TokenUsage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=input_tokens + output_tokens,
        )
        session.add_usage(usage, self.client.estimate_cost(usage))

    def export_history(self, session_id: str) -> list[dict[str, str | float]]:
        session = self.get_session(session_id)
        if not session:
            return []
        history: list[dict[str, str | float]] = []
        if session.system_prompt:
            history.append({"role": "system", "content": session.system_prompt, "created_at": session.created_at})
        history.extend(
            {"role": turn.role, "content": turn.content, "created_at": turn.created_at}
            for turn in session.turns
        )
        return history

    def session_summary(self, session_id: str) -> dict[str, str | int | float] | None:
        session = self.get_session(session_id)
        if not session:
            return None
        return {
            "session_id": session.session_id,
            "turn_count": len(session.turns),
            "input_tokens": session.total_usage.input_tokens,
            "output_tokens": session.total_usage.output_tokens,
            "total_tokens": session.total_usage.total_tokens,
            "total_cost_cny": session.total_cost_cny,
            "created_at": session.created_at,
            "updated_at": session.updated_at,
        }

    def _evict_if_needed(self) -> None:
        while len(self._sessions) > self.max_sessions:
            self._sessions.popitem(last=False)
