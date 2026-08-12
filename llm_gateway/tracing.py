\
\
\
\
\
\
   
from __future__ import annotations

import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

@dataclass
class Span:
    name: str
    start: float
    end: Optional[float] = None
    attrs: Dict[str, Any] = field(default_factory=dict)

    def finish(self, **attrs: Any) -> None:
        self.end = time.perf_counter()
        self.attrs.update(attrs)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "duration_ms": round((self.end - self.start) * 1000, 3) if self.end else None,
            "attrs": self.attrs,
        }

class Trace:
    def __init__(self, trace_id: str, tenant: str):
        self.trace_id = trace_id
        self.tenant = tenant
        self.t0 = time.perf_counter()
        self.spans: List[Span] = []
        self.attrs: Dict[str, Any] = {}

    def span(self, name: str, **attrs: Any) -> Span:
        s = Span(name=name, start=time.perf_counter(), attrs=attrs)
        self.spans.append(s)
        return s

    def event(self, name: str, **attrs: Any) -> None:
        s = self.span(name, **attrs)
        s.end = s.start

    def to_dict(self) -> dict:
        return {
            "trace_id": self.trace_id,
            "tenant": self.tenant,
            "total_ms": round((time.perf_counter() - self.t0) * 1000, 3),
            "attrs": self.attrs,
            "spans": [s.to_dict() for s in self.spans],
        }

class Tracer:
    def __init__(self, enabled: bool = True, max_traces: int = 500):
        self.enabled = enabled
        self.max_traces = max_traces
        self._traces: "OrderedDict[str, Trace]" = OrderedDict()

    def start(self, trace_id: str, tenant: str) -> Trace:
        trace = Trace(trace_id, tenant)
        if self.enabled:
            self._traces[trace_id] = trace
            while len(self._traces) > self.max_traces:
                self._traces.popitem(last=False)
        return trace

    def get(self, trace_id: str) -> Optional[Trace]:
        return self._traces.get(trace_id)

    def recent(self, limit: int = 20) -> List[dict]:
        items = list(self._traces.values())[-limit:]
        return [{"trace_id": t.trace_id, "tenant": t.tenant,
                 "total_ms": round((time.perf_counter() - t.t0) * 1000, 3),
                 "spans": len(t.spans)} for t in reversed(items)]
