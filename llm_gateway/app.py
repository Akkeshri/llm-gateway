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
import json
import time
import uuid
from contextlib import asynccontextmanager
from typing import AsyncIterator, Optional

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse

from . import metrics as m
from .backends import build_backends
from .backends.base import BackendError
from .cache import ExactCache, SemanticCache
from .config import Config
from .embedder import HashingEmbedder, build_embedder
from .guardrails import Guardrails
from .inference import ContinuousBatcher, SpeculativeDecoder
from .ratelimit import AdmissionController, RateLimiter
from .registry import ModelRegistry
from .router import Route, Router
from .tenancy import TenantResolver
from .tracing import Tracer
from .schemas import (
    ChatCompletionChunk,
    ChatCompletionRequest,
    ChatCompletionResponse,
    ChunkChoice,
    DeltaMessage,
    ModelCard,
    ModelList,
)
from .tokens import approx_tokens

class Gateway:
                                                               

    def __init__(self, config_path: Optional[str] = None):
        self.cfg = Config.load(config_path)

                                                                                
                                        
        self.registry = ModelRegistry.from_config(self.cfg.registry)
        inf = self.cfg.inference
        spec_cfg = inf.get("speculative", {}) or {}
        spec = (
            SpeculativeDecoder(k=spec_cfg.get("k", 4), acceptance=spec_cfg.get("acceptance", 0.7))
            if spec_cfg.get("enabled")
            else None
        )
        self.batcher = ContinuousBatcher(
            max_batch_size=inf.get("max_batch_size", 16),
            step_base_ms=inf.get("step_base_ms", 5.0),
            step_per_seq_ms=inf.get("step_per_seq_ms", 1.2),
            speculative=spec,
        )
        self.embedder = HashingEmbedder(dim=256)

        self.backends = build_backends(self.cfg.backends, batcher=self.batcher)
        self.router = Router(self.cfg.routing, self.backends)

                                       
        self.tenants = TenantResolver(self.cfg.auth)
        self.ratelimiter = RateLimiter()
        self.admission = AdmissionController(self.cfg.admission.get("max_concurrency", 64))
        gr = self.cfg.guardrails
        self.guardrails = Guardrails(
            input_mode=gr.get("input", {}).get("mode", "flag"),
            redact_output=gr.get("output", {}).get("redact_pii", True),
        )
        tr = self.cfg.tracing
        self.tracer = Tracer(enabled=tr.get("enabled", True), max_traces=tr.get("max_traces", 500))

        cache_cfg = self.cfg.cache
        exact_cfg = cache_cfg.get("exact", {})
        self.exact = ExactCache(
            enabled=exact_cfg.get("enabled", True),
            ttl_seconds=exact_cfg.get("ttl_seconds", 3600),
            max_entries=exact_cfg.get("max_entries", 1000),
        )
        sem_cfg = cache_cfg.get("semantic", {})
        self.semantic = SemanticCache(
            embedder=build_embedder(cache_cfg, self.cfg.backends),
            enabled=sem_cfg.get("enabled", True),
            threshold=sem_cfg.get("threshold", 0.95),
            max_entries=sem_cfg.get("max_entries", 500),
        )
        self.stats = m.StatsAggregator()

        res = self.cfg.resilience
        self.timeout = res.get("timeout_seconds", 60)
        self.retries = res.get("retries", 2)
        self.fallback_model = res.get("fallback_model")

    async def call_with_resilience(
        self, req: ChatCompletionRequest, route: Route
    ) -> tuple[ChatCompletionResponse, str, bool]:
\
\
\
\
           
        attempts = self.retries + 1
        last_exc: Optional[Exception] = None
        for attempt in range(attempts):
            try:
                resp = await asyncio.wait_for(
                    route.backend.chat(req, route.upstream_model),
                    timeout=self.timeout,
                )
                return resp, route.backend.name, False
            except (BackendError, asyncio.TimeoutError) as exc:
                last_exc = exc
                await asyncio.sleep(0.05 * (attempt + 1))                 

                                                                            
        if self.fallback_model and route.model_alias != self.fallback_model:
            fb_alias, fb_backend, fb_upstream = self.router._resolve_alias(self.fallback_model)
            resp = await asyncio.wait_for(
                fb_backend.chat(req, fb_upstream), timeout=self.timeout
            )
            resp.model = fb_alias
            m.FALLBACKS.labels(from_model=route.model_alias, to_model=fb_alias).inc()
            return resp, fb_backend.name, True
        raise last_exc                      

    def constraint_route(self, req: ChatCompletionRequest) -> Optional[str]:
\
                                                               
        max_ttft = req.extra.get("max_ttft_ms")
        max_cost = req.extra.get("max_cost_per_1k")
        if max_ttft is None and max_cost is None:
            return None
        return self.registry.select(max_ttft_ms=max_ttft, max_cost_per_1k=max_cost)

    async def start(self) -> None:
        await self.batcher.start()

    async def stop(self) -> None:
        await self.batcher.stop()

    async def aclose(self) -> None:
        for backend in self.backends.values():
            await backend.aclose()

def create_app(config_path: Optional[str] = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.gw = Gateway(config_path)
        await app.state.gw.start()
        m.CACHE_SIZE.labels(kind="exact").set(0)
        m.CACHE_SIZE.labels(kind="semantic").set(0)
        yield
        await app.state.gw.stop()
        await app.state.gw.aclose()

    app = FastAPI(title="llm-gateway", version="0.1.0", lifespan=lifespan)

    @app.middleware("http")
    async def add_request_id(request: Request, call_next):
        request.state.request_id = uuid.uuid4().hex
        request.state.t0 = time.perf_counter()
        response = await call_next(request)
        response.headers["x-request-id"] = request.state.request_id
        response.headers["x-gateway-latency-ms"] = str(
            round((time.perf_counter() - request.state.t0) * 1000, 2)
        )
        return response

                                                                               
    @app.get("/v1/models")
    async def list_models() -> ModelList:
        gw: Gateway = app.state.gw
        return ModelList(data=[ModelCard(id=n) for n in gw.router.available_models()])

    @app.post("/v1/chat/completions")
    async def chat_completions(request: Request):
        gw: Gateway = app.state.gw

                                                                                
        auth_header = request.headers.get("authorization", "")
        api_key = auth_header[7:].strip() if auth_header.lower().startswith("bearer ") else None
        tenant = gw.tenants.resolve(api_key)
        if tenant is None:
            return JSONResponse({"error": {"message": "invalid or missing API key"}}, status_code=401)

                                                                                
        allowed, retry_after = gw.ratelimiter.allow(tenant.id, tenant.rate_rps, tenant.burst)
        if not allowed:
            m.RATE_LIMITED.labels(tenant.id).inc()
            return JSONResponse(
                {"error": {"message": "rate limit exceeded", "type": "rate_limit"}},
                status_code=429, headers={"Retry-After": str(retry_after)},
            )

                                                                                
        if not gw.admission.try_acquire():
            m.SHED.inc()
            return JSONResponse(
                {"error": {"message": "server overloaded, retry shortly"}},
                status_code=503, headers={"Retry-After": "1"},
            )

        trace = gw.tracer.start(request.state.request_id, tenant.id)
        try:
            body = await request.json()
            known = {"model", "messages", "stream", "temperature", "max_tokens"}
            extra = {k: v for k, v in body.items() if k not in known}
            req = ChatCompletionRequest(
                model=body.get("model", gw.router.default),
                messages=body.get("messages", []),
                stream=bool(body.get("stream", False)),
                temperature=body.get("temperature", 1.0),
                max_tokens=body.get("max_tokens"),
                tenant=tenant.id,
                extra=extra,
            )
            trace.attrs.update({"model": req.model, "stream": req.stream})
            t0 = time.perf_counter()
            headers: dict = {}

                                                                                
            gspan = trace.span("guardrail_input")
            prompt_text = "\n".join(msg.content for msg in req.messages)
            flagged, reasons = gw.guardrails.scan_input(prompt_text)
            gspan.finish(flagged=flagged, reasons=reasons)
            if flagged:
                if gw.guardrails.input_mode == "block":
                    m.GUARDRAIL_BLOCKS.labels("blocked").inc()
                    return JSONResponse(
                        {"error": {"message": "request blocked by input guardrail", "reasons": reasons}},
                        status_code=400,
                    )
                m.GUARDRAIL_BLOCKS.labels("flagged").inc()
                headers["x-gateway-guardrail"] = ",".join(reasons)

                                                                                
            routed_by = None
            forced = gw.constraint_route(req)
            if forced:
                req.model = forced
                routed_by = "constraints"

                                                                                
            cspan = trace.span("cache_lookup")
            cached, cache_kind = gw.exact.get(req), "exact"
            if cached is None:
                cached, cache_kind = gw.semantic.get(req), "semantic"
            cspan.finish(hit=cached is not None, kind=cache_kind if cached else None)
            if cached is not None:
                _record(gw, req.model, "cache", cache_kind, cached, t0)
                saved = gw.registry.cost_usd(req.model, cached.usage.prompt_tokens, cached.usage.completion_tokens)
                if saved:
                    m.COST_SAVED.labels(req.model).inc(saved)
                    gw.stats.add_cost_saved(saved)
                if req.stream:
                    return _sse(_replay_stream(cached), headers=headers)
                cached = _finish_output(gw, cached, trace, headers)
                return JSONResponse(cached.model_dump(), headers=headers)

                                                                                
            try:
                route = gw.router.route(req)
            except KeyError as exc:
                return JSONResponse({"error": {"message": str(exc)}}, status_code=400)
            headers["x-gateway-model"] = route.model_alias
            headers["x-gateway-backend"] = route.backend.name
            if route.intent:
                headers["x-gateway-intent"] = route.intent
            if routed_by:
                headers["x-gateway-routed-by"] = routed_by
            trace.span("route").finish(model=route.model_alias, backend=route.backend.name)

                                                                                
            if req.stream:
                return _sse(_live_stream(gw, req, route, t0), headers=headers)

                                                                                
            bspan = trace.span("backend_call")
            try:
                resp, served_backend, fell_back = await gw.call_with_resilience(req, route)
            except (BackendError, asyncio.TimeoutError) as exc:
                bspan.finish(error=str(exc))
                m.REQUESTS.labels(req.model, route.backend.name, "miss", "error").inc()
                return JSONResponse({"error": {"message": str(exc)}}, status_code=502)
            bspan.finish(backend=served_backend, fell_back=fell_back)

            if fell_back:
                headers["x-gateway-fallback"] = "true"
                headers["x-gateway-backend"] = served_backend
            gw.exact.put(req, resp)
            gw.semantic.put(req, resp)
            _sync_cache_gauges(gw)
            _record(gw, req.model, served_backend, "miss", resp, t0)

                                                                                
            cost_model = resp.model if fell_back else route.model_alias
            cost = gw.registry.cost_usd(cost_model, resp.usage.prompt_tokens, resp.usage.completion_tokens)
            if cost:
                m.COST.labels(cost_model).inc(cost)
                gw.stats.add_cost(cost)
            headers["x-gateway-cost-usd"] = f"{cost:.6f}"

                                                                                
            resp = _finish_output(gw, resp, trace, headers)
            return JSONResponse(resp.model_dump(), headers=headers)
        finally:
                                                                                  
                                                                               
                                                               
            gw.admission.release()

    @app.post("/v1/embeddings")
    async def embeddings(request: Request):
\
\
\
\
\
           
        gw: Gateway = app.state.gw
        body = await request.json()
        raw = body.get("input", "")
        model = body.get("model", "hashing-embed")
        items = raw if isinstance(raw, list) else [raw]
        data, total = [], 0
        for i, text in enumerate(items):
            data.append({"object": "embedding", "index": i, "embedding": gw.embedder.embed(str(text))})
            total += approx_tokens(str(text))
        return {"object": "list", "data": data, "model": model,
                "usage": {"prompt_tokens": total, "total_tokens": total}}

                                                                                
    @app.get("/stats")
    async def stats():
        gw: Gateway = app.state.gw
        snap = gw.stats.snapshot()
        snap["cache"]["exact_entries"] = len(gw.exact)
        snap["cache"]["semantic_entries"] = len(gw.semantic)
        return snap

    @app.get("/inference/stats")
    async def inference_stats():
                                                                    
        gw: Gateway = app.state.gw
        s = gw.batcher.stats()
        m.BATCH_OCCUPANCY.set(s.get("avg_batch_occupancy", 0.0))
        if "spec_acceptance_rate" in s:
            m.SPEC_ACCEPTANCE.set(s["spec_acceptance_rate"])
        return {"engine": s, "registry": gw.registry.as_dict()}

    @app.get("/traces")
    async def traces(limit: int = 20):
        return {"traces": app.state.gw.tracer.recent(limit)}

    @app.get("/trace/{trace_id}")
    async def trace(trace_id: str):
        t = app.state.gw.tracer.get(trace_id)
        if t is None:
            return JSONResponse({"error": {"message": "trace not found"}}, status_code=404)
        return t.to_dict()

    @app.get("/metrics")
    async def prometheus_metrics():
        payload, content_type = m.render_prometheus()
        return Response(content=payload, media_type=content_type)

    @app.get("/healthz")
    async def healthz():
        return {"status": "ok"}

    return app

                                                                               
def _record(gw: Gateway, model: str, backend: str, cache: str, resp: ChatCompletionResponse, t0: float) -> None:
    latency = time.perf_counter() - t0
    status = "ok"
    m.REQUESTS.labels(model, backend, cache, status).inc()
    m.LATENCY.labels(model, backend, cache).observe(latency)
    m.TOKENS.labels(model, "prompt").inc(resp.usage.prompt_tokens)
    m.TOKENS.labels(model, "completion").inc(resp.usage.completion_tokens)
    gw.stats.record(model, latency, cache, resp.usage.prompt_tokens, resp.usage.completion_tokens)

def _sync_cache_gauges(gw: Gateway) -> None:
    m.CACHE_SIZE.labels(kind="exact").set(len(gw.exact))
    m.CACHE_SIZE.labels(kind="semantic").set(len(gw.semantic))

def _finish_output(gw: Gateway, resp: ChatCompletionResponse, trace, headers: dict) -> ChatCompletionResponse:
                                                                       
    if not gw.guardrails.redact_output:
        return resp
    redacted, n = gw.guardrails.clean_output(resp.choices[0].message.content)
    trace.span("guardrail_output").finish(pii_redactions=n)
    if n:
        resp.choices[0].message.content = redacted
        m.PII_REDACTIONS.inc(n)
        headers["x-gateway-pii-redacted"] = str(n)
    return resp

def _sse(chunks: AsyncIterator[str], headers: Optional[dict] = None) -> StreamingResponse:
    return StreamingResponse(chunks, media_type="text/event-stream", headers=headers)

def _chunk_line(chunk: ChatCompletionChunk) -> str:
    return f"data: {json.dumps(chunk.model_dump())}\n\n"

async def _replay_stream(resp: ChatCompletionResponse) -> AsyncIterator[str]:
                                                                               
    text = resp.choices[0].message.content
    for word in text.split(" "):
        chunk = ChatCompletionChunk(
            id=resp.id, model=resp.model,
            choices=[ChunkChoice(delta=DeltaMessage(content=word + " "))],
        )
        yield _chunk_line(chunk)
    yield _done_line(resp.id, resp.model)

async def _live_stream(gw: Gateway, req: ChatCompletionRequest, route: Route, t0: float) -> AsyncIterator[str]:
                                                                                
    parts: list[str] = []
    stream_id = f"chatcmpl-stream-{int(time.time()*1000)}"
    try:
        async for delta in route.backend.stream(req, route.upstream_model):
            if not parts:                                             
                m.TTFT.labels(route.model_alias).observe(time.perf_counter() - t0)
            parts.append(delta)
            chunk = ChatCompletionChunk(
                id=stream_id, model=route.model_alias,
                choices=[ChunkChoice(delta=DeltaMessage(content=delta))],
            )
            yield _chunk_line(chunk)
    except (BackendError, asyncio.TimeoutError) as exc:
        err = {"error": {"message": str(exc)}}
        yield f"data: {json.dumps(err)}\n\n"
        yield "data: [DONE]\n\n"
        return

    yield _done_line(stream_id, route.model_alias)

    full = "".join(parts)
    from .schemas import Usage
    prompt_text = "\n".join(msg.content for msg in req.messages)
    resp = ChatCompletionResponse.of(
        route.model_alias, full,
        Usage(
            prompt_tokens=approx_tokens(prompt_text),
            completion_tokens=approx_tokens(full),
            total_tokens=approx_tokens(prompt_text) + approx_tokens(full),
        ),
    )
    gw.exact.put(req, resp)
    gw.semantic.put(req, resp)
    _sync_cache_gauges(gw)
    _record(gw, req.model, route.backend.name, "miss", resp, t0)

def _done_line(stream_id: str, model: str) -> str:
    final = ChatCompletionChunk(
        id=stream_id, model=model,
        choices=[ChunkChoice(delta=DeltaMessage(), finish_reason="stop")],
    )
    return _chunk_line(final) + "data: [DONE]\n\n"

                                                     
app = create_app()
