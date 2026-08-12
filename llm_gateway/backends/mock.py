\
\
\
\
\
   
from __future__ import annotations

import asyncio
import hashlib
from typing import Any, AsyncIterator, Dict

from ..schemas import ChatCompletionRequest, ChatCompletionResponse, Usage
from ..tokens import approx_tokens
from .base import Backend

def _canned_reply(model: str, prompt: str) -> str:
\
\
\
\
       
    digest = hashlib.md5(prompt.encode("utf-8")).hexdigest()[:8]
    flavor = {
        "mock-fast": "Here is a quick answer",
        "mock-smart": "Let me reason about that step by step. First, consider the goal;"
        " then weigh the options; the answer",
    }.get(model, "Response")
    snippet = prompt.strip().replace("\n", " ")[:80]
    return f"[{model}#{digest}] {flavor} to: \"{snippet}\"."

class MockBackend(Backend):
    def __init__(self, name: str, spec: Dict[str, Any]):
        super().__init__(name, spec)
        self.token_delay_ms = int(spec.get("token_delay_ms", 8))

    async def chat(
        self, req: ChatCompletionRequest, upstream_model: str
    ) -> ChatCompletionResponse:
        prompt = "\n".join(m.content for m in req.messages)
        text = _canned_reply(upstream_model, prompt)
                                                                 
        await asyncio.sleep(self.token_delay_ms / 1000.0 * max(1, len(text.split())))
        usage = Usage(
            prompt_tokens=approx_tokens(prompt),
            completion_tokens=approx_tokens(text),
            total_tokens=approx_tokens(prompt) + approx_tokens(text),
        )
        return ChatCompletionResponse.of(upstream_model, text, usage)

    async def stream(
        self, req: ChatCompletionRequest, upstream_model: str
    ) -> AsyncIterator[str]:
        prompt = "\n".join(m.content for m in req.messages)
        text = _canned_reply(upstream_model, prompt)
        for word in text.split(" "):
            await asyncio.sleep(self.token_delay_ms / 1000.0)
            yield word + " "
