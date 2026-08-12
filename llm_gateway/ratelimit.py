                                                                     
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Dict, Tuple

@dataclass
class TokenBucket:
    rate: float                                      
    capacity: float                  
    tokens: float = field(default=0.0)
    ts: float = field(default_factory=time.monotonic)

    def __post_init__(self):
        if self.tokens == 0.0:
            self.tokens = self.capacity

    def allow(self, cost: float = 1.0) -> Tuple[bool, float]:
                                                                                 
        now = time.monotonic()
        self.tokens = min(self.capacity, self.tokens + (now - self.ts) * self.rate)
        self.ts = now
        if self.tokens >= cost:
            self.tokens -= cost
            return True, 0.0
        return False, round((cost - self.tokens) / self.rate, 3)

class RateLimiter:
                                   

    def __init__(self):
        self._buckets: Dict[str, TokenBucket] = {}

    def allow(self, tenant_id: str, rate: float, burst: int) -> Tuple[bool, float]:
        bucket = self._buckets.get(tenant_id)
        if bucket is None:
            bucket = TokenBucket(rate=rate, capacity=burst)
            self._buckets[tenant_id] = bucket
        return bucket.allow()

class AdmissionController:
\
\
                      

    def __init__(self, max_concurrency: int):
        self.max = max_concurrency
        self.in_flight = 0

    def try_acquire(self) -> bool:
        if self.in_flight >= self.max:
            return False
        self.in_flight += 1
        return True

    def release(self) -> None:
        self.in_flight = max(0, self.in_flight - 1)
