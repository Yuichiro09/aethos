from __future__ import annotations

from .lmstudio import LMStudioClient
from .prompts.translation import build_translate_messages


class LLMService:
    def __init__(self, client: LMStudioClient) -> None:
        self._client = client

    async def close(self) -> None:
        await self._client.close()

    async def translate(
        self,
        *,
        text: str,
        target_lang: str = "en",
        source_lang: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 512,
    ) -> str:
        messages = build_translate_messages(
            text=text,
            target_lang=target_lang,
            source_lang=source_lang,
        )
        return await self._client.chat_completions(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
