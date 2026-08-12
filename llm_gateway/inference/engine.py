                                                                             
from __future__ import annotations

import asyncio
import hashlib
from dataclasses import dataclass, field
from typing import List, Optional

                                                                                
                                                                         
_FILLER = (
    "the response continues with additional grounded detail covering the request "
    "in a clear and concise manner until the token budget is reached"
).split()

def plan_tokens(model: str, prompt: str, max_tokens: int) -> List[str]:
\
\
\
\
\
       
    digest = hashlib.md5(prompt.encode("utf-8")).hexdigest()[:8]
    snippet = prompt.strip().replace("\n", " ")[:48]
    head = f"[{model}#{digest}] answering: \"{snippet}\" —".split()
    toks = head[:]
    i = 0
    while len(toks) < max(1, max_tokens):
        toks.append(_FILLER[i % len(_FILLER)])
        i += 1
    return toks[: max(1, max_tokens)]

@dataclass
class Sequence:
                                                              

    id: str
    model: str
    tokens: List[str]                                              
    cursor: int = 0
    submit_t: float = 0.0
    first_token_t: float = 0.0
    finish_t: float = 0.0
    queue: Optional[asyncio.Queue] = None                                  
    done: Optional[asyncio.Event] = None

    def init_channels(self) -> None:
        self.queue = asyncio.Queue()
        self.done = asyncio.Event()

    def next_token(self) -> Optional[str]:
        if self.cursor >= len(self.tokens):
            return None
        tok = self.tokens[self.cursor]
        self.cursor += 1
        return tok

    @property
    def finished(self) -> bool:
        return self.cursor >= len(self.tokens)

    @property
    def emitted(self) -> int:
        return self.cursor
