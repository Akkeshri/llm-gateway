\
\
\
\
   
from __future__ import annotations

import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from llm_gateway.inference import ContinuousBatcher, SpeculativeDecoder
from llm_gateway.inference.engine import Sequence, plan_tokens

async def _run(max_batch_size: int, n_requests: int, tokens: int, speculative=None) -> dict:
    b = ContinuousBatcher(
        max_batch_size=max_batch_size,
        step_base_ms=5.0, step_per_seq_ms=1.2,
        speculative=speculative,
    )
    await b.start()
    seqs = [
        Sequence(id=f"seq-{i}", model="local-fast", tokens=plan_tokens("local-fast", f"query {i}", tokens))
        for i in range(n_requests)
    ]
    t0 = time.perf_counter()
    for s in seqs:
        await b.submit(s)
    for s in seqs:                                                        
        while await s.queue.get() is not None:
            pass
    wall = time.perf_counter() - t0
    await b.stop()
    stats = b.stats()
    stats["wall_s"] = round(wall, 3)
    stats["throughput_tok_s"] = round(b.total_tokens / wall, 1)
    return stats

def main() -> None:
    N, TOK = 96, 24

    print("\n  Continuous batching — throughput vs batch size")
    print("  " + "-" * 60)
    print(f"  {'batch':>6} {'occupancy':>10} {'tokens/s':>10} {'avg TTFT ms':>12} {'wall s':>8}")
    baseline_tps = None
    for bs in (1, 4, 8, 16):
        s = asyncio.run(_run(bs, N, TOK))
        baseline_tps = baseline_tps or s["throughput_tok_s"]
        speedup = s["throughput_tok_s"] / baseline_tps
        print(f"  {bs:>6} {s['avg_batch_occupancy']:>10} {s['throughput_tok_s']:>10} "
              f"{s['avg_ttft_ms']:>12} {s['wall_s']:>8}   {speedup:.1f}x")

    print("\n  Speculative decoding — same batch size, draft+target vs plain")
    print("  " + "-" * 60)
    plain = asyncio.run(_run(8, N, 48))
    spec = asyncio.run(_run(8, N, 48, speculative=SpeculativeDecoder(k=4, acceptance=0.75)))
    print(f"  plain        steps={plain['steps']:>4}  tokens/s={plain['throughput_tok_s']:>8}")
    print(f"  speculative  steps={spec['steps']:>4}  tokens/s={spec['throughput_tok_s']:>8}  "
          f"acceptance={spec['spec_acceptance_rate']}  "
          f"step-reduction={plain['steps']/spec['steps']:.2f}x")
    print()

if __name__ == "__main__":
    main()
