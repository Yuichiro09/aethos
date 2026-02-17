from __future__ import annotations

from .lmstudio import LMStudioClient
from .prompts.chat import build_chat_messages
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

    async def chat(
        self,
        *,
        system_prompt: str,
        history: list[dict[str, str]],
        user_text: str,
        temperature: float = 0.4,
        max_tokens: int = 500,
    ) -> str:
        messages = build_chat_messages(
            system_prompt=system_prompt,
            history=history,
            user_text=user_text,
        )
        return await self._client.chat_completions(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
