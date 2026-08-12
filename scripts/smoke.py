                                                            
import json
import httpx

BASE = "http://localhost:8080"

def main():
    with httpx.Client(base_url=BASE, timeout=30.0) as c:
        print("=== 1. non-streaming chat (mock-fast) ===")
        r = c.post("/v1/chat/completions",
                   json={"model": "mock-fast", "messages": [{"role": "user", "content": "hello"}]})
        b = r.json()
        print("  content:", b["choices"][0]["message"]["content"])
        print("  usage:  ", b["usage"])

        print("\n=== 2. smart routing (model=auto) ===")
        for prompt in ["write a python quicksort function",
                       "explain the tradeoffs of this design",
                       "good morning how are you"]:
            r = c.post("/v1/chat/completions",
                       json={"model": "auto", "messages": [{"role": "user", "content": prompt}]})
            print(f"  {prompt[:38]:40s} -> intent={r.headers.get('x-gateway-intent'):9s} model={r.headers.get('x-gateway-model')}")

        print("\n=== 3. streaming SSE ===")
        with c.stream("POST", "/v1/chat/completions",
                      json={"model": "mock-fast", "stream": True,
                            "messages": [{"role": "user", "content": "stream this"}]}) as s:
            n_chunks, text = 0, ""
            for line in s.iter_lines():
                if not line.startswith("data:"):
                    continue
                payload = line[5:].strip()
                if payload == "[DONE]":
                    break
                n_chunks += 1
                delta = json.loads(payload)["choices"][0]["delta"].get("content")
                if delta:
                    text += delta
            print(f"  received {n_chunks} chunks, reassembled: {text.strip()!r}")

        print("\n=== 4. exact cache (same prompt twice) ===")
        p = {"model": "mock-fast", "messages": [{"role": "user", "content": "cache benchmark prompt"}]}
        r1 = c.post("/v1/chat/completions", json=p)
        r2 = c.post("/v1/chat/completions", json=p)
        print(f"  cold: {r1.headers['x-gateway-latency-ms']:>8} ms")
        print(f"  warm: {r2.headers['x-gateway-latency-ms']:>8} ms  (cache hit)")

        print("\n=== 5. semantic cache (paraphrase) ===")
        c.post("/v1/chat/completions", json={"model": "mock-fast",
               "messages": [{"role": "user", "content": "what is the capital city of france"}]})
        r = c.post("/v1/chat/completions", json={"model": "mock-fast",
               "messages": [{"role": "user", "content": "what is the capital city of france"}]})
        print(f"  repeat query latency: {r.headers['x-gateway-latency-ms']} ms")

        print("\n=== 6. /stats ===")
        print("  " + json.dumps(c.get("/stats").json(), indent=2).replace("\n", "\n  "))

        print("\n=== 7. /metrics (sample) ===")
        for line in c.get("/metrics").text.splitlines():
            if line.startswith("gateway_requests_total") or line.startswith("gateway_tokens_total"):
                print("  " + line)

if __name__ == "__main__":
    main()
