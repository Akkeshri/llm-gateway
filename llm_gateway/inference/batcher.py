\
\
\
\
\
\
\
\
\
\
\
\
   
from __future__ import annotations

import asyncio
import time

from .engine import Sequence
from .speculative import SpeculativeDecoder

class ContinuousBatcher:
    def __init__(
        self,
        max_batch_size: int = 16,
        step_base_ms: float = 5.0,
        step_per_seq_ms: float = 1.2,
        speculative: SpeculativeDecoder | None = None,
    ):
        self.max_batch_size = max_batch_size
        self.step_base_ms = step_base_ms
        self.step_per_seq_ms = step_per_seq_ms
        self.speculative = speculative

        self._pending: "asyncio.Queue[Sequence]" = asyncio.Queue()
        self._active: list[Sequence] = []
        self._task: asyncio.Task | None = None
        self._running = False

                 
        self.steps = 0
        self.total_tokens = 0
        self._occupancy_sum = 0
        self._ttfts: list[float] = []

    async def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def submit(self, seq: Sequence) -> Sequence:
        seq.init_channels()
        seq.submit_t = time.perf_counter()
        await self._pending.put(seq)
        return seq

    def _admit(self) -> None:
        while len(self._active) < self.max_batch_size and not self._pending.empty():
            self._active.append(self._pending.get_nowait())

    async def _loop(self) -> None:
        while self._running:
            self._admit()
            if not self._active:
                await asyncio.sleep(0.0005)
                continue

            batch = len(self._active)
            step_ms = self.step_base_ms + self.step_per_seq_ms * batch
            await asyncio.sleep(step_ms / 1000.0)                                      

            self.steps += 1
            self._occupancy_sum += batch
            now = time.perf_counter()
            finished: list[Sequence] = []

            for seq in self._active:
                advance = self.speculative.tokens_this_step(seq) if self.speculative else 1
                for _ in range(advance):
                    tok = seq.next_token()
                    if tok is None:
                        break
                    if seq.first_token_t == 0.0:
                        seq.first_token_t = now
                        self._ttfts.append(now - seq.submit_t)
                    assert seq.queue is not None
                    seq.queue.put_nowait(tok)
                    self.total_tokens += 1
                if seq.finished:
                    seq.finish_t = now
                    assert seq.queue is not None and seq.done is not None
                    seq.queue.put_nowait(None)                           
                    seq.done.set()
                    finished.append(seq)

            for seq in finished:
                self._active.remove(seq)

    def stats(self) -> dict:
        avg_occ = round(self._occupancy_sum / self.steps, 2) if self.steps else 0.0
        avg_ttft = round(1000 * sum(self._ttfts) / len(self._ttfts), 2) if self._ttfts else 0.0
        out = {
            "steps": self.steps,
            "total_tokens_generated": self.total_tokens,
            "avg_batch_occupancy": avg_occ,
            "max_batch_size": self.max_batch_size,
            "avg_ttft_ms": avg_ttft,
            "active": len(self._active),
            "speculative": bool(self.speculative),
        }
        if self.speculative:
            out["spec_acceptance_rate"] = self.speculative.acceptance_rate
            out["spec_k"] = self.speculative.k
        return out
