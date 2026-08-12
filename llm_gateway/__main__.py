                                          
from __future__ import annotations

import uvicorn

from .config import Config

def main() -> None:
    cfg = Config.load()
    server = cfg.server
    host = server.get("host", "0.0.0.0")
    port = int(server.get("port", 8080))
    print(f"llm-gateway serving on http://{host}:{port}  (docs at /docs)")
    uvicorn.run("llm_gateway.app:app", host=host, port=port, log_level="info")

if __name__ == "__main__":
    main()
