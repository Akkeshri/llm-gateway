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

import hashlib

from .engine import Sequence

class SpeculativeDecoder:
    def __init__(self, k: int = 4, acceptance: float = 0.7):
        self.k = k
        self.acceptance = acceptance
        self.proposed = 0
        self.accepted = 0

    def _rand(self, seq_id: str, cursor: int, i: int) -> float:
        h = hashlib.md5(f"{seq_id}:{cursor}:{i}".encode("utf-8")).hexdigest()
        return (int(h[:8], 16) % 10_000) / 10_000.0

    def tokens_this_step(self, seq: Sequence) -> int:
\
\
\
\
\
           
        accepted = 0
        for i in range(self.k):
            self.proposed += 1
            if self._rand(seq.id, seq.cursor, i) < self.acceptance:
                accepted += 1
            else:
                break
        self.accepted += accepted
        return accepted + 1

    @property
    def acceptance_rate(self) -> float:
        return round(self.accepted / self.proposed, 4) if self.proposed else 0.0
