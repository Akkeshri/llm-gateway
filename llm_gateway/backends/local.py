\
\
\
\
\
\
\
   
from __future__ import annotations

import uuid
from typing import Any, AsyncIterator, Dict

from ..inference.batcher import ContinuousBatcher
from ..inference.engine import Sequence, plan_tokens
from ..schemas import ChatCompletionRequest, ChatCompletionResponse, Usage
from ..tokens import approx_tokens
from .base import Backend

class LocalBatchedBackend(Backend):
    def __init__(self, name: str, spec: Dict[str, Any], batcher: ContinuousBatcher):
        super().__init__(name, spec)
        if batcher is None:
            raise ValueError("LocalBatchedBackend requires a ContinuousBatcher")
        self.batcher = batcher
        self.default_max_tokens = int(spec.get("max_tokens", 24))

    def _make_sequence(self, req: ChatCompletionRequest, upstream_model: str) -> Sequence:
        prompt = "\n".join(m.content for m in req.messages)
        max_tok = req.max_tokens or self.default_max_tokens
        return Sequence(
            id=f"seq-{uuid.uuid4().hex[:12]}",
            model=upstream_model,
            tokens=plan_tokens(upstream_model, prompt, max_tok),
        )

    async def stream(
        self, req: ChatCompletionRequest, upstream_model: str
    ) -> AsyncIterator[str]:
        seq = self._make_sequence(req, upstream_model)
        await self.batcher.submit(seq)
        assert seq.queue is not None
        while True:
            tok = await seq.queue.get()
            if tok is None:
                break
            yield tok + " "

    async def chat(
        self, req: ChatCompletionRequest, upstream_model: str
    ) -> ChatCompletionResponse:
        parts = [tok async for tok in self.stream(req, upstream_model)]
        text = "".join(parts).strip()
        prompt = "\n".join(m.content for m in req.messages)
        usage = Usage(
            prompt_tokens=approx_tokens(prompt),
            completion_tokens=len(parts),
            total_tokens=approx_tokens(prompt) + len(parts),
        )
        return ChatCompletionResponse.of(upstream_model, text, usage)
