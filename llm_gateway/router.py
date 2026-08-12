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

import re
from dataclasses import dataclass
from typing import Dict, Tuple

from .backends.base import Backend
from .schemas import ChatCompletionRequest

@dataclass
class Route:
    model_alias: str                                                      
    backend: Backend
    upstream_model: str                                    
    intent: str | None = None                                                  

                                                                              
                                                                               
_CODING = re.compile(
    r"\b(code|function|bug|debug|python|java|golang|rust|typescript|sql|regex|"
    r"compile|stack ?trace|refactor|unit test|api|class|method|algorithm)\b",
    re.I,
)
_REASONING = re.compile(
    r"\b(why|prove|reason|explain|analyz|analyse|compare|trade-?off|design|"
    r"architect|step by step|derive|calculate|plan)\b",
    re.I,
)

def classify_intent(text: str) -> str:
                                                                               
    coding_hits = len(_CODING.findall(text))
    reasoning_hits = len(_REASONING.findall(text))
    if coding_hits and coding_hits >= reasoning_hits:
        return "coding"
    if reasoning_hits:
        return "reasoning"
    return "chat"

class Router:
    def __init__(self, routing_cfg: Dict, backends: Dict[str, Backend]):
        self.cfg = routing_cfg
        self.backends = backends
        self.models = routing_cfg.get("models", {})
        self.default = routing_cfg.get("default")
        self.smart = routing_cfg.get("smart", {}) or {}

    def _resolve_alias(self, alias: str) -> Tuple[str, Backend, str]:
                                                                                 
        spec = self.models.get(alias)
        if spec is None:
            if self.default and self.default in self.models:
                alias = self.default
                spec = self.models[alias]
            else:
                raise KeyError(f"unknown model {alias!r} and no usable default")
        backend = self.backends[spec["backend"]]
        return alias, backend, spec.get("upstream_model", alias)

    def route(self, req: ChatCompletionRequest) -> Route:
                             
        if self.smart.get("enabled") and req.model == self.smart.get("trigger_model"):
            intent = classify_intent(req.last_user_text())
            alias = self.smart.get("intents", {}).get(intent) or self.default
            alias, backend, upstream = self._resolve_alias(alias)
            return Route(alias, backend, upstream, intent=intent)

                        
        alias, backend, upstream = self._resolve_alias(req.model)
        return Route(alias, backend, upstream)

    def available_models(self) -> list[str]:
        names = list(self.models.keys())
        if self.smart.get("enabled") and self.smart.get("trigger_model"):
            names.insert(0, self.smart["trigger_model"])
        return names
