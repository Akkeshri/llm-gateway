\
\
\
\
\
\
\
   
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

@dataclass
class ModelCard:
    name: str
    backend: str
    upstream_model: str
    quant: str = "fp16"                                              
    ctx_len: int = 8192
    price_in: float = 0.0                                 
    price_out: float = 0.0                                 
    est_ttft_ms: float = 0.0
    est_tps: float = 0.0                               
    engine: str = "proxy"                         

class ModelRegistry:
    def __init__(self, cards: Dict[str, ModelCard]):
        self.cards = cards

    @classmethod
    def from_config(cls, registry_cfg: dict) -> "ModelRegistry":
        cards: Dict[str, ModelCard] = {}
        for name, spec in (registry_cfg.get("models", {}) or {}).items():
            cards[name] = ModelCard(name=name, **spec)
        return cls(cards)

    def get(self, model: str) -> Optional[ModelCard]:
        return self.cards.get(model)

    def cost_usd(self, model: str, prompt_tokens: int, completion_tokens: int) -> float:
        c = self.cards.get(model)
        if not c:
            return 0.0
        return round(prompt_tokens / 1e6 * c.price_in + completion_tokens / 1e6 * c.price_out, 6)

    def select(
        self,
        max_ttft_ms: Optional[float] = None,
        max_cost_per_1k: Optional[float] = None,
        min_ctx: Optional[int] = None,
    ) -> Optional[str]:
\
\
\
\
\
           
        candidates: List[ModelCard] = []
        for c in self.cards.values():
            blended_per_1k = (c.price_in + c.price_out) / 2 / 1000.0
            if max_ttft_ms is not None and c.est_ttft_ms > max_ttft_ms:
                continue
            if max_cost_per_1k is not None and blended_per_1k > max_cost_per_1k:
                continue
            if min_ctx is not None and c.ctx_len < min_ctx:
                continue
            candidates.append(c)
        if not candidates:
            return None
        candidates.sort(key=lambda c: ((c.price_in + c.price_out), c.est_ttft_ms))
        return candidates[0].name

    def as_dict(self) -> dict:
        return {n: vars(c) for n, c in self.cards.items()}
