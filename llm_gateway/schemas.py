\
\
\
\
   
from __future__ import annotations

import time
import uuid
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

def _rid(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex}"

class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant", "tool"]
    content: str = ""

class ChatCompletionRequest(BaseModel):
    model: str
    messages: List[ChatMessage]
    stream: bool = False
    temperature: float = 1.0
    max_tokens: Optional[int] = None
                                                                             
                                                                  
    tenant: str = "public"
                                                                               
                                              
    extra: Dict[str, Any] = Field(default_factory=dict)

    def last_user_text(self) -> str:
        for msg in reversed(self.messages):
            if msg.role == "user":
                return msg.content
        return ""

    def cache_key_payload(self) -> Dict[str, Any]:
\
\
\
\
\
           
        return {
            "tenant": self.tenant,
            "model": self.model,
            "messages": [m.model_dump() for m in self.messages],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }

class Usage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

class Choice(BaseModel):
    index: int = 0
    message: ChatMessage
    finish_reason: str = "stop"

class ChatCompletionResponse(BaseModel):
    id: str = Field(default_factory=lambda: _rid("chatcmpl"))
    object: str = "chat.completion"
    created: int = Field(default_factory=lambda: int(time.time()))
    model: str
    choices: List[Choice]
    usage: Usage = Field(default_factory=Usage)

    @classmethod
    def of(cls, model: str, content: str, usage: Usage) -> "ChatCompletionResponse":
        return cls(
            model=model,
            choices=[Choice(message=ChatMessage(role="assistant", content=content))],
            usage=usage,
        )

                                                                               
class DeltaMessage(BaseModel):
    role: Optional[str] = None
    content: Optional[str] = None

class ChunkChoice(BaseModel):
    index: int = 0
    delta: DeltaMessage
    finish_reason: Optional[str] = None

class ChatCompletionChunk(BaseModel):
    id: str
    object: str = "chat.completion.chunk"
    created: int = Field(default_factory=lambda: int(time.time()))
    model: str
    choices: List[ChunkChoice]

class ModelCard(BaseModel):
    id: str
    object: str = "model"
    created: int = Field(default_factory=lambda: int(time.time()))
    owned_by: str = "llm-gateway"

class ModelList(BaseModel):
    object: str = "list"
    data: List[ModelCard]
