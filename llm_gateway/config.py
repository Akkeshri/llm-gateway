                                                                 
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict

import yaml

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.yaml"

class Config:
\
\
\
\
       

    def __init__(self, data: Dict[str, Any]):
        self._data = data

    @classmethod
    def load(cls, path: str | os.PathLike | None = None) -> "Config":
        cfg_path = Path(path) if path else DEFAULT_CONFIG_PATH
        with open(cfg_path, "r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
        return cls(data)

                                                                                
    @property
    def server(self) -> Dict[str, Any]:
        return self._data.get("server", {})

    @property
    def backends(self) -> Dict[str, Any]:
        return self._data.get("backends", {})

    @property
    def routing(self) -> Dict[str, Any]:
        return self._data.get("routing", {})

    @property
    def cache(self) -> Dict[str, Any]:
        return self._data.get("cache", {})

    @property
    def resilience(self) -> Dict[str, Any]:
        return self._data.get("resilience", {})

    @property
    def registry(self) -> Dict[str, Any]:
        return self._data.get("registry", {})

    @property
    def inference(self) -> Dict[str, Any]:
        return self._data.get("inference", {})

    @property
    def auth(self) -> Dict[str, Any]:
        return self._data.get("auth", {})

    @property
    def admission(self) -> Dict[str, Any]:
        return self._data.get("admission", {})

    @property
    def guardrails(self) -> Dict[str, Any]:
        return self._data.get("guardrails", {})

    @property
    def tracing(self) -> Dict[str, Any]:
        return self._data.get("tracing", {})

    def raw(self) -> Dict[str, Any]:
        return self._data
