# llm-gateway

OpenAI-compatible multi-model LLM gateway with routing, caching, rate limits, guardrails, and metrics.

## Run

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python -m llm_gateway
```

Serves on http://localhost:8080

```bash
python scripts/smoke.py
python bench/inference_demo.py
```
