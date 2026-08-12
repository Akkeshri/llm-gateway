\
\
\
\
   
from __future__ import annotations

import json
from typing import Any, AsyncIterator, Dict

import httpx

from ..schemas import ChatCompletionRequest, ChatCompletionResponse, Usage
from .base import Backend, BackendError

class OllamaBackend(Backend):
    def __init__(self, name: str, spec: Dict[str, Any]):
        super().__init__(name, spec)
        self.base_url = spec.get("base_url", "http://localhost:11434/v1").rstrip("/")
        self._client = httpx.AsyncClient(timeout=httpx.Timeout(120.0))

    def _payload(self, req: ChatCompletionRequest, upstream_model: str, stream: bool) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "model": upstream_model,
            "messages": [m.model_dump() for m in req.messages],
            "stream": stream,
            "temperature": req.temperature,
        }
        if req.max_tokens is not None:
            payload["max_tokens"] = req.max_tokens
        payload.update(req.extra)
        return payload

    async def chat(
        self, req: ChatCompletionRequest, upstream_model: str
    ) -> ChatCompletionResponse:
        try:
            resp = await self._client.post(
                f"{self.base_url}/chat/completions",
                json=self._payload(req, upstream_model, stream=False),
            )
            resp.raise_for_status()
            data = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise BackendError(f"ollama chat failed: {exc}") from exc

        content = data["choices"][0]["message"]["content"]
        usage = Usage(**data.get("usage", {})) if data.get("usage") else Usage()
        out = ChatCompletionResponse.of(upstream_model, content, usage)
        return out

    async def stream(
        self, req: ChatCompletionRequest, upstream_model: str
    ) -> AsyncIterator[str]:
        try:
            async with self._client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                json=self._payload(req, upstream_model, stream=True),
            ) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    data = line[len("data:"):].strip()
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                        delta = chunk["choices"][0]["delta"].get("content")
                    except (ValueError, KeyError, IndexError):
                        continue
                    if delta:
                        yield delta
        except httpx.HTTPError as exc:
            raise BackendError(f"ollama stream failed: {exc}") from exc

    async def aclose(self) -> None:
        await self._client.aclose()
