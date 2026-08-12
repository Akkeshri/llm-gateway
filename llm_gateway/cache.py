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
import json
import time
from collections import OrderedDict
from typing import List, Optional, Tuple

from .embedder import Embedder, cosine
from .schemas import ChatCompletionRequest, ChatCompletionResponse

def _hash_payload(payload: dict) -> str:
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()

class ExactCache:
    def __init__(self, enabled: bool = True, ttl_seconds: int = 3600, max_entries: int = 1000):
        self.enabled = enabled
        self.ttl = ttl_seconds
        self.max_entries = max_entries
                                       
        self._store: "OrderedDict[str, Tuple[float, ChatCompletionResponse]]" = OrderedDict()

    def _now(self) -> float:
        return time.time()

    def get(self, req: ChatCompletionRequest) -> Optional[ChatCompletionResponse]:
        if not self.enabled:
            return None
        key = _hash_payload(req.cache_key_payload())
        entry = self._store.get(key)
        if not entry:
            return None
        expires_at, resp = entry
        if self._now() > expires_at:
            self._store.pop(key, None)
            return None
        self._store.move_to_end(key)             
        return resp

    def put(self, req: ChatCompletionRequest, resp: ChatCompletionResponse) -> None:
        if not self.enabled:
            return
        key = _hash_payload(req.cache_key_payload())
        self._store[key] = (self._now() + self.ttl, resp)
        self._store.move_to_end(key)
        while len(self._store) > self.max_entries:
            self._store.popitem(last=False)                

    def __len__(self) -> int:
        return len(self._store)

class SemanticCache:
    def __init__(
        self,
        embedder: Embedder,
        enabled: bool = True,
        threshold: float = 0.95,
        max_entries: int = 500,
    ):
        self.embedder = embedder
        self.enabled = enabled
        self.threshold = threshold
        self.max_entries = max_entries
                                                      
        self._store: List[Tuple[str, str, List[float], ChatCompletionResponse]] = []

    def get(self, req: ChatCompletionRequest) -> Optional[ChatCompletionResponse]:
        if not self.enabled or not self._store:
            return None
        query = req.last_user_text()
        if not query:
            return None
        emb = self.embedder.embed(query)
        best_sim = -1.0
        best_resp: Optional[ChatCompletionResponse] = None
        for tenant, model, cached_emb, resp in self._store:
            if tenant != req.tenant or model != req.model:
                continue                                                       
            sim = cosine(emb, cached_emb)
            if sim > best_sim:
                best_sim, best_resp = sim, resp
        if best_resp is not None and best_sim >= self.threshold:
            return best_resp
        return None

    def put(self, req: ChatCompletionRequest, resp: ChatCompletionResponse) -> None:
        if not self.enabled:
            return
        query = req.last_user_text()
        if not query:
            return
        emb = self.embedder.embed(query)
        self._store.append((req.tenant, req.model, emb, resp))
        if len(self._store) > self.max_entries:
            self._store.pop(0)

    def __len__(self) -> int:
        return len(self._store)
