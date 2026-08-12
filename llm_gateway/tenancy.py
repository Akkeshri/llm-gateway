\
\
\
\
\
\
   
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional

@dataclass
class Tenant:
    id: str
    rate_rps: float
    burst: int

class TenantResolver:
    def __init__(self, cfg: dict):
        self.required = bool(cfg.get("required", False))
        self.default = Tenant(
            id=cfg.get("default_tenant", "public"),
            rate_rps=float(cfg.get("default_rate_rps", 20)),
            burst=int(cfg.get("default_burst", 40)),
        )
        self._by_key: Dict[str, Tenant] = {}
        for entry in cfg.get("tenants", []) or []:
            self._by_key[entry["api_key"]] = Tenant(
                id=entry["tenant"],
                rate_rps=float(entry.get("rate_rps", self.default.rate_rps)),
                burst=int(entry.get("burst", self.default.burst)),
            )

    def resolve(self, api_key: Optional[str]) -> Optional[Tenant]:
\
                                                                                  
        if api_key and api_key in self._by_key:
            return self._by_key[api_key]
        if self.required:
            return None
        return self.default
