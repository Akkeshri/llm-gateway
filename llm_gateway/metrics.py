\
\
\
\
\
   
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

REQUESTS = Counter(
    "gateway_requests_total",
    "Total chat requests handled.",
    ["model", "backend", "cache", "status"],
)
LATENCY = Histogram(
    "gateway_request_latency_seconds",
    "End-to-end request latency.",
    ["model", "backend", "cache"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 30),
)
TOKENS = Counter(
    "gateway_tokens_total",
    "Tokens processed.",
    ["model", "direction"],                                  
)
CACHE_SIZE = Gauge(
    "gateway_cache_entries",
    "Entries currently held in a cache.",
    ["kind"],                    
)
FALLBACKS = Counter(
    "gateway_fallbacks_total",
    "Times a request was served by the fallback model after the routed backend failed.",
    ["from_model", "to_model"],
)
TTFT = Histogram(
    "gateway_ttft_seconds",
    "Time to first token (streaming).",
    ["model"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2, 5),
)
COST = Counter(
    "gateway_cost_usd_total",
    "Estimated spend, in USD, by model.",
    ["model"],
)
COST_SAVED = Counter(
    "gateway_cost_saved_usd_total",
    "Estimated USD saved by serving from cache instead of a paid backend.",
    ["model"],
)
BATCH_OCCUPANCY = Gauge(
    "gateway_batch_occupancy",
    "Average sequences per step in the continuous batcher.",
)
RATE_LIMITED = Counter(
    "gateway_rate_limited_total",
    "Requests rejected by the per-tenant rate limiter.",
    ["tenant"],
)
SHED = Counter(
    "gateway_load_shed_total",
    "Requests shed by admission control when at capacity.",
)
GUARDRAIL_BLOCKS = Counter(
    "gateway_guardrail_blocks_total",
    "Requests blocked or flagged by the input guardrail.",
    ["action"],                     
)
PII_REDACTIONS = Counter(
    "gateway_pii_redactions_total",
    "PII spans redacted from responses.",
)
SPEC_ACCEPTANCE = Gauge(
    "gateway_speculative_acceptance_rate",
    "Measured speculative-decoding draft-token acceptance rate.",
)

def render_prometheus() -> tuple[bytes, str]:
    return generate_latest(), CONTENT_TYPE_LATEST

class StatsAggregator:
                                                            

    def __init__(self, window: int = 1000):
        self._lock = threading.Lock()
        self._latencies: Dict[str, Deque[float]] = defaultdict(lambda: deque(maxlen=window))
        self._counts: Dict[str, int] = defaultdict(int)
        self._cache_hits: Dict[str, int] = defaultdict(int)                           
        self._tokens: Dict[str, int] = defaultdict(int)                           
        self._cost = 0.0
        self._cost_saved = 0.0
        self._started = time.time()

    def record(self, model: str, latency_s: float, cache: str, prompt_toks: int, completion_toks: int) -> None:
        with self._lock:
            self._latencies[model].append(latency_s)
            self._counts[model] += 1
            self._cache_hits[cache] += 1
            self._tokens["prompt"] += prompt_toks
            self._tokens["completion"] += completion_toks

    def add_cost(self, usd: float) -> None:
        with self._lock:
            self._cost += usd

    def add_cost_saved(self, usd: float) -> None:
        with self._lock:
            self._cost_saved += usd

    @staticmethod
    def _percentile(values: list[float], pct: float) -> float:
        if not values:
            return 0.0
        s = sorted(values)
        k = max(0, min(len(s) - 1, int(round((pct / 100.0) * (len(s) - 1)))))
        return round(s[k] * 1000, 2)      

    def snapshot(self) -> dict:
        with self._lock:
            total = sum(self._counts.values())
            elapsed = max(1e-9, time.time() - self._started)
            per_model = {}
            for model, lats in self._latencies.items():
                vals = list(lats)
                per_model[model] = {
                    "requests": self._counts[model],
                    "p50_ms": self._percentile(vals, 50),
                    "p95_ms": self._percentile(vals, 95),
                    "p99_ms": self._percentile(vals, 99),
                }
            hits = self._cache_hits.get("exact", 0) + self._cache_hits.get("semantic", 0)
            hit_rate = (hits / total) if total else 0.0
            return {
                "total_requests": total,
                "requests_per_sec": round(total / elapsed, 2),
                "cache": {
                    "exact_hits": self._cache_hits.get("exact", 0),
                    "semantic_hits": self._cache_hits.get("semantic", 0),
                    "misses": self._cache_hits.get("miss", 0),
                    "hit_rate": round(hit_rate, 3),
                },
                "tokens": {
                    "prompt": self._tokens["prompt"],
                    "completion": self._tokens["completion"],
                    "completion_per_sec": round(self._tokens["completion"] / elapsed, 1),
                },
                "cost": {
                    "spent_usd": round(self._cost, 6),
                    "saved_by_cache_usd": round(self._cost_saved, 6),
                },
                "per_model": per_model,
            }
