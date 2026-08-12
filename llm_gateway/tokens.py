\
\
\
\
\
   
from __future__ import annotations

def approx_tokens(text: str) -> int:
    if not text:
        return 0
    words = text.split()
                                                                    
    return max(1, round(len(words) * 1.3))
