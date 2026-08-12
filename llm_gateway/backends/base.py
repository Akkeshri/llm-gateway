                                                  
from __future__ import annotations

import abc
from typing import Any, AsyncIterator, Dict

from ..schemas import ChatCompletionRequest, ChatCompletionResponse

class BackendError(Exception):
                                                                                    

class Backend(abc.ABC):
\
\
\
\
\
       

    def __init__(self, name: str, spec: Dict[str, Any]):
        self.name = name
        self.spec = spec

    @abc.abstractmethod
    async def chat(
        self, req: ChatCompletionRequest, upstream_model: str
    ) -> ChatCompletionResponse:
        ...

    @abc.abstractmethod
    async def stream(
        self, req: ChatCompletionRequest, upstream_model: str
    ) -> AsyncIterator[str]:
        ...
                                                     
        yield                      

    async def aclose(self) -> None:
                                                             
        return None
