from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Deque


@dataclass(frozen=True)
class ChatKey:
    channel_id: int
    user_id: int


class ChatHistoryStore:
    def __init__(self, *, max_turns: int, max_message_chars: int = 2000) -> None:
        self._max_turns = max(1, max_turns)
        self._max_message_chars = max(1, max_message_chars)
        self._store: dict[ChatKey, Deque[dict[str, str]]] = defaultdict(
            lambda: deque(maxlen=self._max_turns * 2)
        )

    def get(self, key: ChatKey) -> list[dict[str, str]]:
        return list(self._store.get(key, deque()))

    def append_user(self, key: ChatKey, content: str) -> None:
        self._store[key].append({"role": "user", "content": content[: self._max_message_chars]})

    def append_assistant(self, key: ChatKey, content: str) -> None:
        self._store[key].append({"role": "assistant", "content": content[: self._max_message_chars]})
