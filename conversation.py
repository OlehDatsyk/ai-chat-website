"""
conversation.py
================
Conversation persistence layer.

Conversations are stored as JSON on disk (see `config.CONVERSATIONS_DB_PATH`).
This keeps the project dependency-free (no database server required) while
still surviving app restarts. The `ConversationStore` class is the single
point of access - swap its internals for a real database (SQLite, Postgres,
Redis, ...) in production without touching any calling code, since callers
only depend on this class's public interface (Dependency Inversion).
"""

from __future__ import annotations

import json
import threading
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from config import config
from utils import logger


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id() -> str:
    return uuid.uuid4().hex


@dataclass
class Message:
    """A single chat message belonging to a conversation."""

    id: str
    role: str  # "user" | "assistant" | "system"
    content: str
    created_at: str = field(default_factory=_now_iso)
    tokens: Optional[int] = None
    elapsed_ms: Optional[int] = None
    model: Optional[str] = None
    error: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Conversation:
    """A conversation: an ordered list of messages plus metadata."""

    id: str
    title: str
    created_at: str = field(default_factory=_now_iso)
    updated_at: str = field(default_factory=_now_iso)
    system_prompt: str = field(default_factory=lambda: config.SYSTEM_PROMPT)
    temperature: float = field(default_factory=lambda: config.OPENAI_TEMPERATURE)
    messages: list[Message] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        return data

    @staticmethod
    def from_dict(data: dict[str, Any]) -> "Conversation":
        messages = [Message(**m) for m in data.get("messages", [])]
        return Conversation(
            id=data["id"],
            title=data.get("title", "New Conversation"),
            created_at=data.get("created_at", _now_iso()),
            updated_at=data.get("updated_at", _now_iso()),
            system_prompt=data.get("system_prompt", config.SYSTEM_PROMPT),
            temperature=data.get("temperature", config.OPENAI_TEMPERATURE),
            messages=messages,
        )


class ConversationStore:
    """Thread-safe, file-persisted store of all conversations.

    A single process-wide instance (`store`, below) is used by the Flask app.
    All mutating operations are guarded by a lock and immediately flushed to
    disk so conversation history survives server restarts.
    """

    def __init__(self, db_path: Path):
        self._db_path = db_path
        self._lock = threading.RLock()
        self._conversations: dict[str, Conversation] = {}
        self._load()

    # -- persistence -------------------------------------------------

    def _load(self) -> None:
        if not self._db_path.exists():
            self._conversations = {}
            return
        try:
            raw = json.loads(self._db_path.read_text(encoding="utf-8") or "{}")
            self._conversations = {
                cid: Conversation.from_dict(cdata) for cid, cdata in raw.items()
            }
            logger.info("Loaded %d conversation(s) from %s", len(self._conversations), self._db_path)
        except (json.JSONDecodeError, OSError, KeyError) as exc:
            logger.error("Failed to load conversations DB (%s) - starting fresh: %s", self._db_path, exc)
            self._conversations = {}

    def _flush(self) -> None:
        try:
            serializable = {cid: c.to_dict() for cid, c in self._conversations.items()}
            tmp_path = self._db_path.with_suffix(".tmp")
            tmp_path.write_text(json.dumps(serializable, indent=2, ensure_ascii=False), encoding="utf-8")
            tmp_path.replace(self._db_path)
        except OSError:
            logger.exception("Failed to persist conversations DB to disk.")

    # -- CRUD ----------------------------------------------------------

    def list_conversations(self) -> list[dict[str, Any]]:
        with self._lock:
            items = sorted(
                self._conversations.values(), key=lambda c: c.updated_at, reverse=True
            )
            return [
                {
                    "id": c.id,
                    "title": c.title,
                    "created_at": c.created_at,
                    "updated_at": c.updated_at,
                    "message_count": len(c.messages),
                    "preview": (c.messages[0].content[:80] if c.messages else ""),
                }
                for c in items
            ]

    def create_conversation(self, title: str = "New Conversation") -> Conversation:
        with self._lock:
            conv = Conversation(id=_new_id(), title=title)
            self._conversations[conv.id] = conv
            self._flush()
            logger.info("Created conversation %s (%s)", conv.id, title)
            return conv

    def get_conversation(self, conversation_id: str) -> Optional[Conversation]:
        with self._lock:
            return self._conversations.get(conversation_id)

    def get_or_create(self, conversation_id: Optional[str]) -> Conversation:
        with self._lock:
            if conversation_id and conversation_id in self._conversations:
                return self._conversations[conversation_id]
            return self.create_conversation()

    def rename_conversation(self, conversation_id: str, new_title: str) -> Optional[Conversation]:
        with self._lock:
            conv = self._conversations.get(conversation_id)
            if not conv:
                return None
            conv.title = new_title.strip()[:120] or conv.title
            conv.updated_at = _now_iso()
            self._flush()
            return conv

    def delete_conversation(self, conversation_id: str) -> bool:
        with self._lock:
            if conversation_id in self._conversations:
                del self._conversations[conversation_id]
                self._flush()
                logger.info("Deleted conversation %s", conversation_id)
                return True
            return False

    def clear_conversation(self, conversation_id: str) -> Optional[Conversation]:
        with self._lock:
            conv = self._conversations.get(conversation_id)
            if not conv:
                return None
            conv.messages = []
            conv.updated_at = _now_iso()
            self._flush()
            return conv

    # -- Messages --------------------------------------------------------

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        tokens: Optional[int] = None,
        elapsed_ms: Optional[int] = None,
        model: Optional[str] = None,
        error: bool = False,
    ) -> Message:
        with self._lock:
            conv = self._conversations.get(conversation_id)
            if not conv:
                raise KeyError(f"Conversation {conversation_id} does not exist")

            message = Message(
                id=_new_id(),
                role=role,
                content=content,
                tokens=tokens,
                elapsed_ms=elapsed_ms,
                model=model,
                error=error,
            )
            conv.messages.append(message)
            conv.updated_at = _now_iso()

            # Auto-title new conversations from the first user message.
            if role == "user" and conv.title == "New Conversation":
                conv.title = (content.strip()[:50] + ("..." if len(content.strip()) > 50 else "")) or conv.title

            self._flush()
            return message

    def remove_last_assistant_message(self, conversation_id: str) -> Optional[Message]:
        """Pop the most recent assistant message (used by 'Regenerate')."""
        with self._lock:
            conv = self._conversations.get(conversation_id)
            if not conv or not conv.messages:
                return None
            if conv.messages[-1].role == "assistant":
                removed = conv.messages.pop()
                conv.updated_at = _now_iso()
                self._flush()
                return removed
            return None

    def get_last_user_message(self, conversation_id: str) -> Optional[Message]:
        with self._lock:
            conv = self._conversations.get(conversation_id)
            if not conv:
                return None
            for message in reversed(conv.messages):
                if message.role == "user":
                    return message
            return None

    def history_for_model(self, conversation_id: str) -> list[dict[str, str]]:
        """Return the conversation history in the `[{role, content}, ...]` shape
        expected by the OpenAI Responses API."""
        with self._lock:
            conv = self._conversations.get(conversation_id)
            if not conv:
                return []
            return [{"role": m.role, "content": m.content} for m in conv.messages if not m.error]


# Process-wide singleton store used by app.py
store = ConversationStore(config.CONVERSATIONS_DB_PATH)
