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

import argparse
import asyncio
import statistics
import time
from typing import List

import httpx

async def _one(client: httpx.AsyncClient, url: str, model: str, prompt: str) -> tuple[float, int, str]:
    t0 = time.perf_counter()
    resp = await client.post(
        url,
        json={"model": model, "messages": [{"role": "user", "content": prompt}]},
    )
    dt = time.perf_counter() - t0
    resp.raise_for_status()
    data = resp.json()
    completion_toks = data.get("usage", {}).get("completion_tokens", 0)
                                                                               
                                                                             
    return dt, completion_toks, resp.headers.get("x-gateway-backend", "?")

def _pct(values: List[float], p: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    k = max(0, min(len(s) - 1, int(round((p / 100) * (len(s) - 1)))))
    return s[k] * 1000

async def run(args: argparse.Namespace) -> None:
    url = f"{args.base_url.rstrip('/')}/v1/chat/completions"
    prompts = [
        "Explain how a hash map works.",
        "Write a python function to reverse a linked list.",
        "What are the tradeoffs of microservices?",
        "Summarize the CAP theorem.",
        "Give me a regex for an email address.",
    ]
    sem = asyncio.Semaphore(args.concurrency)
    latencies: List[float] = []
    total_completion_toks = 0

    async with httpx.AsyncClient(timeout=60.0) as client:
                                                                                  
                                                                              
                                                                             
                                   
        if args.repeat_prompt:
            await _one(client, url, args.model, "same cached prompt")

        async def task(i: int):
            nonlocal total_completion_toks
                                                                                  
                                                                                 
            prompt = (
                "same cached prompt"
                if args.repeat_prompt
                else f"{prompts[i % len(prompts)]} (request #{i})"
            )
            async with sem:
                dt, toks, _ = await _one(client, url, args.model, prompt)
            latencies.append(dt)
            total_completion_toks += toks

        t0 = time.perf_counter()
        await asyncio.gather(*(task(i) for i in range(args.requests)))
        wall = time.perf_counter() - t0

    print(f"\n  gateway benchmark  model={args.model}  n={args.requests}  concurrency={args.concurrency}")
    print("  " + "-" * 52)
    print(f"  throughput      {args.requests / wall:8.1f} req/s")
    print(f"  completion toks {total_completion_toks / wall:8.1f} tok/s")
    print(f"  latency p50     {_pct(latencies, 50):8.2f} ms")
    print(f"  latency p95     {_pct(latencies, 95):8.2f} ms")
    print(f"  latency p99     {_pct(latencies, 99):8.2f} ms")
    print(f"  latency mean    {statistics.mean(latencies) * 1000:8.2f} ms")
    print(f"  wall clock      {wall:8.2f} s")
    if args.repeat_prompt:
        print("  (repeat-prompt: after the first request every hit should be a warm cache hit)")

def main() -> None:
    ap = argparse.ArgumentParser(description="Load-test the llm-gateway.")
    ap.add_argument("--base-url", default="http://localhost:8080")
    ap.add_argument("--model", default="mock-fast")
    ap.add_argument("--requests", type=int, default=200)
    ap.add_argument("--concurrency", type=int, default=20)
    ap.add_argument("--repeat-prompt", action="store_true", help="send one identical prompt to show cache speedup")
    asyncio.run(run(ap.parse_args()))

if __name__ == "__main__":
    main()
