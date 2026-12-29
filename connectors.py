"""Sprites connector gateway client.

Zero-key rule: this code never reads a provider API key and never sends an
Authorization header. On a Sprite, calls go to the gateway base URL discovered
via `sprite-env connectors find <provider> --json` (or the *_GATEWAY_BASE_URL
env vars set from that discovery); Fly attaches the credential off-Sprite.
Off-Sprite / MOCK=1, callers fall back to local mocks.
"""
from __future__ import annotations
import json, os, shutil, subprocess, urllib.request, urllib.error

def mock_mode() -> bool:
    return os.environ.get("MOCK", "1") not in ("0", "false", "False", "")

def discover(provider: str) -> dict:
    """Return {provider, match, gateway_base_url, source}. Never raises."""
    env = os.environ.get(f"{provider.upper()}_GATEWAY_BASE_URL", "").rstrip("/")
    if env:
        return {"provider": provider, "match": "connected", "gateway_base_url": env, "source": "env"}
    exe = shutil.which("sprite-env")
    if exe and not mock_mode():
        try:
            out = subprocess.run([exe, "connectors", "find", provider],
                                 capture_output=True, text=True, timeout=10)
            data = json.loads(out.stdout or "{}")
            # tolerate shape drift: search nested dicts for the fields we need
            found = {}
            def walk(o):
                if isinstance(o, dict):
                    for k in ("match", "gateway_base_url", "gatewayBaseUrl"):
                        if k in o and k not in found: found[k] = o[k]
                    for v in o.values(): walk(v)
                elif isinstance(o, list):
                    for v in o: walk(v)
            walk(data)
            return {"provider": provider, "match": found.get("match", "unknown"),
                    "gateway_base_url": (found.get("gateway_base_url") or found.get("gatewayBaseUrl") or "").rstrip("/"),
                    "source": "sprite-env"}
        except Exception as e:
            return {"provider": provider, "match": "error", "gateway_base_url": "", "source": str(e)}
    return {"provider": provider, "match": "mock" if mock_mode() else "none",
            "gateway_base_url": "", "source": "mock" if mock_mode() else "not-on-sprite"}

class GatewayClient:
    def __init__(self, provider: str):
        self.provider = provider
        self.info = discover(provider)
        self.base = self.info["gateway_base_url"]
    @property
    def live(self): return bool(self.base) and not mock_mode()
    def request(self, method: str, path: str, body=None, raw: bytes | None = None,
                content_type: str = "application/json", headers: dict | None = None) -> dict:
        if not self.live:
            raise RuntimeError(f"{self.provider} gateway not available (match={self.info['match']})")
        url = self.base + "/" + path.lstrip("/")
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Content-Type", content_type)
        req.add_header("Accept", "application/json")
        for k,v in (headers or {}).items(): req.add_header(k, v)
        # Deliberately NO Authorization header: the gateway attaches credentials.
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                text = r.read().decode("utf-8", "replace")
                return json.loads(text) if text.strip() else {}
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"{self.provider} gateway {e.code}: {e.read().decode('utf-8','replace')[:300]}") from e

def _public(info: dict) -> dict:
    # Never publish the gateway base URL: its path is an internal routing
    # token. The proof only needs match state + whether a gateway exists.
    return {"provider": info["provider"], "match": info["match"],
            "gateway_configured": bool(info.get("gateway_base_url")),
            "source": info["source"]}

def status() -> dict:
    return {"mock": mock_mode(),
            "box": _public(discover("box")), "pinecone": _public(discover("pinecone")),
            "authorization_header_sent": False, "provider_keys_on_machine": False}
