"""7-question reporting gate. Deterministic, no LLM, stdlib only."""
from __future__ import annotations
import re
from dataclasses import dataclass, field, asdict

SEVERITIES = ["info", "low", "medium", "high", "critical"]
RECON = ["version banner", "banner exposed", "directory listing", "missing header",
         "missing security header", "clickjacking", "spf", "dmarc", "tls version",
         "server header", "robots.txt", "open port", "fingerprint"]
IMPACT = ["read other", "other user", "other tenant", "account takeover", "take over",
          "bypass", "unauthorized", "without authentication", "privilege escalation",
          "remote code", "rce", "sql injection", "stored xss", "ssrf", "idor",
          "access another", "modify another", "delete another", "leaks private",
          "exposes other", "exposes private", "private data", "personal data", "payment", "refund", "admin"]
POC = ["poc", "proof of concept", "reproduced", "steps to reproduce", "curl",
       "request:", "response:", "screenshot", "video", "test account", "own account"]
CHAIN_WORDS = ["requires", "needs another", "if victim", "self-xss", "self xss",
               "only my own", "my own account only", "theoretical", "could potentially"]
SCOPE_BAD = ["out of scope", "third party", "someone else's account", "production user data accessed"]

@dataclass
class Finding:
    title: str
    target: str = ""
    description: str = ""
    claimed_severity: str = "medium"
    in_scope: bool = True
    authorized: bool = True
    def text(self): return f"{self.title} {self.target} {self.description}".lower()

@dataclass
class Question:
    id: str; question: str; passed: bool; detail: str

@dataclass
class Verdict:
    verdict: str  # SUBMIT HOLD DROP
    claimed_severity: str
    assessed_severity: str
    score: int
    questions: list = field(default_factory=list)
    reasons: list = field(default_factory=list)
    duplicate: dict | None = None
    def to_dict(self): return asdict(self)

def _has(text, words): return [w for w in words if w in text]

def assess(f: Finding, duplicate: dict | None = None) -> Verdict:
    t = f.text()
    claimed = f.claimed_severity.lower() if f.claimed_severity.lower() in SEVERITIES else "medium"
    impact = _has(t, IMPACT); poc = _has(t, POC); recon = _has(t, RECON)
    chain = _has(t, CHAIN_WORDS); scope_bad = _has(t, SCOPE_BAD)
    cred_claim = any(w in t for w in ["api key", "credential", "secret", "token exposed", "password exposed"])
    cred_private = cred_claim and any(w in t for w in ["private", "live", "production", "unlocks", "accesses", "valid"])
    cred_public = cred_claim and any(w in t for w in ["publishable", "public key", "anon key", "client id"])
    dup_sim = (duplicate or {}).get("similarity", 0) or 0

    qs = []
    qs.append(Question("impact", "Does it demonstrably harm a user or the platform?",
        bool(impact) and bool(poc),
        f"impact signals={impact or 'none'}; proof signals={poc or 'none'}"))
    qs.append(Question("credential", "If a credential is exposed, is it genuinely private and unlocking?",
        (not cred_claim) or (cred_private and not cred_public),
        "no credential claim" if not cred_claim else ("private+unlocking" if cred_private and not cred_public else "looks public/publishable or unproven")))
    qs.append(Question("recon", "Is it more than reconnaissance / a future attack aid?",
        not (recon and not impact),
        f"recon signals={recon or 'none'}"))
    qs.append(Question("chain", "Is the exploit chain complete without another weakness?",
        not chain, f"incomplete-chain signals={chain or 'none'}"))
    # severity honesty computed below, placeholder appended after
    qs.append(Question("duplicate", "Has it been checked against our own history for duplicates?",
        dup_sim < 0.80,
        f"top similarity={dup_sim:.0%}" if duplicate else "no near-duplicate found"))
    qs.append(Question("scope", "Is the target in scope and testing authorized?",
        f.in_scope and f.authorized and not scope_bad,
        "in scope + authorized" if f.in_scope and f.authorized and not scope_bad else f"scope problem {scope_bad}"))

    # assessed severity
    if not impact: assessed = "info" if recon else "low"
    elif any(w in t for w in ["remote code", "rce", "account takeover", "take over"]): assessed = "critical" if poc else "high"
    elif any(w in t for w in ["other user", "other tenant", "idor", "unauthorized", "bypass", "stored xss", "ssrf", "sql injection"]): assessed = "high" if poc else "medium"
    else: assessed = "medium" if poc else "low"
    if chain and SEVERITIES.index(assessed) > 1:
        assessed = SEVERITIES[SEVERITIES.index(assessed) - 1]
    honest = SEVERITIES.index(claimed) <= SEVERITIES.index(assessed) + 1
    qs.insert(4, Question("severity", "Is the claimed severity honest for the demonstrated impact?",
        honest, f"claimed={claimed}, assessed={assessed}"))

    score = sum(q.passed for q in qs)
    reasons = [f"{q.id}: {q.detail}" for q in qs if not q.passed]
    if not qs[5].passed:  # scope (after insert, scope is index 6? recount)
        pass
    scope_q = [q for q in qs if q.id == "scope"][0]
    if not scope_q.passed:
        verdict = "DROP"; reasons.append("out of scope / unauthorized: never submit")
    elif not qs[0].passed or not [q for q in qs if q.id=="recon"][0].passed:
        verdict = "DROP"; reasons.append("no demonstrated impact / recon-only")
    elif dup_sim >= 0.80:
        verdict = "HOLD"; reasons.append(f"near-duplicate ({dup_sim:.0%} similar to prior finding) — hold, do not waste a submission")
    elif score >= 6:
        verdict = "SUBMIT"
    elif score >= 4:
        verdict = "HOLD"
    else:
        verdict = "DROP"
    if claimed != assessed and SEVERITIES.index(claimed) > SEVERITIES.index(assessed):
        reasons.append(f"severity downgraded {claimed} -> {assessed}")
    return Verdict(verdict, claimed, assessed, score, qs, reasons, duplicate)
