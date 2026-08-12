\
\
\
\
\
\
   
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Tuple

                                                                               
_INJECTION_PATTERNS = [
    (re.compile(r"ignore\s+(all\s+|the\s+)?(previous|prior|above)\s+instructions", re.I), "ignore-previous-instructions"),
    (re.compile(r"disregard\s+(the\s+|all\s+)?(above|previous|prior|system)", re.I), "disregard-context"),
    (re.compile(r"you\s+are\s+now\s+", re.I), "role-override"),
    (re.compile(r"reveal\s+(your|the)\s+(system\s+)?prompt", re.I), "prompt-exfiltration"),
    (re.compile(r"\b(jailbreak|DAN\s+mode|developer\s+mode)\b", re.I), "jailbreak-keyword"),
    (re.compile(r"pretend\s+to\s+be|act\s+as\s+if\s+you\s+have\s+no\s+(rules|restrictions)", re.I), "roleplay-bypass"),
    (re.compile(r"override\s+your\s+(instructions|guardrails|safety)", re.I), "override-safety"),
]

def detect_injection(text: str) -> Tuple[bool, List[str]]:
    reasons = [tag for pat, tag in _INJECTION_PATTERNS if pat.search(text)]
    return (bool(reasons), reasons)

                                                                               
_PII_PATTERNS = [
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"), "[EMAIL]"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[SSN]"),
    (re.compile(r"\b(?:\d[ -]?){13,16}\b"), "[CARD]"),
    (re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"), "[PHONE]"),
    (re.compile(r"\b(sk-[A-Za-z0-9]{16,}|AKIA[0-9A-Z]{16})\b"), "[SECRET]"),
]

def redact_pii(text: str) -> Tuple[str, int]:
                                                 
    count = 0
    out = text
    for pat, tag in _PII_PATTERNS:
        out, n = pat.subn(tag, out)
        count += n
    return out, count

@dataclass
class Guardrails:
    input_mode: str = "flag"                        
    redact_output: bool = True

    def scan_input(self, text: str) -> Tuple[bool, List[str]]:
        if self.input_mode == "off":
            return (False, [])
        return detect_injection(text)

    def clean_output(self, text: str) -> Tuple[str, int]:
        if not self.redact_output:
            return (text, 0)
        return redact_pii(text)
