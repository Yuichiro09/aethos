from __future__ import annotations

import asyncio
import json
from typing import Any

import aiohttp


class LMStudioError(RuntimeError):
    pass


class LMStudioTimeout(LMStudioError):
    pass


class LMStudioHTTPError(LMStudioError):
    def __init__(self, status: int, body_preview: str) -> None:
        super().__init__(f"HTTP {status}: {body_preview}")
        self.status = status
        self.body_preview = body_preview


class LMStudioClient:
    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        timeout_sec: float = 60,
        api_key: str | None = None,
    ) -> None:
        self.base_url = base_url
        self.model = model
        self.timeout_sec = timeout_sec
        self.api_key = api_key

        self._session: aiohttp.ClientSession | None = None

    def _endpoint(self, path: str) -> str:
        base = self.base_url.rstrip("/")
        if base.endswith("/v1"):
            return f"{base}{path}"
        return f"{base}/v1{path}"

    async def _session_for_requests(self) -> aiohttp.ClientSession:
        if self._session is not None and not self._session.closed:
            return self._session

        timeout = aiohttp.ClientTimeout(total=self.timeout_sec)
        self._session = aiohttp.ClientSession(timeout=timeout)
        return self._session

    async def close(self) -> None:
        if self._session is not None and not self._session.closed:
            await self._session.close()

    async def chat_completions(
        self,
        *,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 512,
    ) -> str:
        session = await self._session_for_requests()
        url = self._endpoint("/chat/completions")

        headers: dict[str, str] = {}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        try:
            async with session.post(url, json=payload, headers=headers) as response:
                body_text = await response.text()
                if response.status != 200:
                    raise LMStudioHTTPError(response.status, body_text[:500])

            data = json.loads(body_text)
        except LMStudioHTTPError:
            raise
        except (asyncio.TimeoutError, aiohttp.ClientConnectionError) as exc:
            raise LMStudioTimeout(str(exc)) from exc
        except Exception as exc:
            raise LMStudioError(str(exc)) from exc

        try:
            choices = data["choices"]
            message = choices[0]["message"]
            content = message["content"]
        except Exception as exc:
            raise LMStudioError(f"Unexpected response format: {data!r}") from exc

        if not isinstance(content, str):
            raise LMStudioError(f"Unexpected content type: {type(content)!r}")

        return content
