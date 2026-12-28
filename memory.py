"""Duplicate memory: Pinecone via Sprites connector, local mock fallback."""
from __future__ import annotations
import json, math, os, re
from collections import Counter
from pathlib import Path
from connectors import GatewayClient

SEED = Path(__file__).parent / "seed" / "findings.json"
INDEX = os.environ.get("PINECONE_INDEX", "gatekeeper-findings")
STOP = set("the a an and or of to in on for with via is are was were this that it as at by from".split())

def _tokens(text): return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP and len(w) > 2]
def _cosine(a, b):
    ca, cb = Counter(_tokens(a)), Counter(_tokens(b))
    if not ca or not cb: return 0.0
    dot = sum(ca[w] * cb[w] for w in ca.keys() & cb.keys())
    return dot / (math.sqrt(sum(v*v for v in ca.values())) * math.sqrt(sum(v*v for v in cb.values())))

def load_seed():
    return json.loads(SEED.read_text()) if SEED.exists() else []

class Memory:
    def __init__(self):
        self.client = GatewayClient("pinecone")
        self.seed = load_seed()
    @property
    def live(self): return self.client.live
    def search(self, text: str, top_k: int = 3) -> list[dict]:
        if self.live:
            try:
                emb = self.client.request("POST", "embed",
                    {"model": "multilingual-e5-large",
                     "parameters": {"input_type": "query", "truncate": "END"},
                     "inputs": [{"text": text}]},
                    headers={"X-Pinecone-API-Version": "2025-10"})
                vec = emb["data"][0]["values"]
                res = self.client.request("POST", f"indexes/{INDEX}/query",
                    {"vector": vec, "top_k": top_k, "include_metadata": True},
                    headers={"X-Pinecone-API-Version": "2025-10"})
                out = []
                for h in res.get("matches", []):
                    f = h.get("metadata") or {}
                    out.append({"id": h.get("id"), "title": f.get("title", ""),
                                "outcome": f.get("outcome", ""), "date": f.get("date", ""),
                                "severity": f.get("severity", ""),
                                "similarity": round(float(h.get("score") or 0), 3),
                                "source": "pinecone-connector"})
                if out: return out
            except Exception:
                pass  # degrade to local, honestly labelled
        scored = sorted(({"id": s["id"], "title": s["title"], "outcome": s["outcome"],
                          "date": s["date"], "severity": s["severity"],
                          "similarity": round(_cosine(text, s["title"] + " " + s["description"]), 3),
                          "source": "local-mock"} for s in self.seed),
                        key=lambda x: -x["similarity"])
        return [s for s in scored[:top_k] if s["similarity"] > 0]
    def top_duplicate(self, text: str) -> dict | None:
        hits = self.search(text, 1)
        return hits[0] if hits else None
    def seed_remote(self) -> dict:
        if not self.live:
            return {"mode": "mock", "seeded": len(self.seed)}
        texts = [s["title"] + ". " + s["description"] for s in self.seed]
        emb = self.client.request("POST", "embed",
            {"model": "multilingual-e5-large",
             "parameters": {"input_type": "passage", "truncate": "END"},
             "inputs": [{"text": t} for t in texts]},
            headers={"X-Pinecone-API-Version": "2025-10"})
        vectors = [{"id": s["id"], "values": d["values"],
                    "metadata": {"title": s["title"], "outcome": s["outcome"],
                                 "date": s["date"], "severity": s["severity"]}}
                   for s, d in zip(self.seed, emb["data"])]
        self.client.request("POST", f"indexes/{INDEX}/vectors/upsert",
                            {"vectors": vectors},
                            headers={"X-Pinecone-API-Version": "2025-10"})
        return {"mode": "pinecone-connector", "seeded": len(vectors)}
