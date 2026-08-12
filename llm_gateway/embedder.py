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
import math
import re
from typing import List, Protocol

import httpx

_WORD = re.compile(r"[a-z0-9]+")

def cosine(a: List[float], b: List[float]) -> float:
                                                                              
    return sum(x * y for x, y in zip(a, b))

class Embedder(Protocol):
    def embed(self, text: str) -> List[float]:
        ...

class HashingEmbedder:
                                                                                  

    def __init__(self, dim: int = 256):
        self.dim = dim

    def embed(self, text: str) -> List[float]:
        vec = [0.0] * self.dim
        for tok in _WORD.findall(text.lower()):
            digest = hashlib.md5(tok.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:4], "big") % self.dim
            sign = 1.0 if digest[4] & 1 else -1.0
            vec[idx] += sign
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / norm for x in vec]

class OllamaEmbedder:
                                                              

    def __init__(self, base_url: str, model: str):
        self.url = base_url.rstrip("/") + "/embeddings"
        self.model = model

    def embed(self, text: str) -> List[float]:
        resp = httpx.post(
            self.url, json={"model": self.model, "input": text}, timeout=30.0
        )
        resp.raise_for_status()
        vec = resp.json()["data"][0]["embedding"]
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / norm for x in vec]

def build_embedder(cache_cfg: dict, backends_cfg: dict) -> Embedder:
    sem = cache_cfg.get("semantic", {})
    kind = sem.get("embedder", "hashing")
    if kind == "ollama":
        ollama = backends_cfg.get("ollama", {})
        base = ollama.get("base_url", "http://localhost:11434/v1")
        return OllamaEmbedder(base, sem.get("ollama_embed_model", "nomic-embed-text"))
    return HashingEmbedder()
