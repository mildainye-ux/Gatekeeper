"""Evidence filing: Box via Sprites connector, local mock fallback."""
from __future__ import annotations
import json, os, uuid
from datetime import datetime, timezone
from pathlib import Path
from connectors import GatewayClient

LOCAL = Path(os.environ.get("GATEKEEPER_ARCHIVE", Path(__file__).parent / "archive_local"))

class Archive:
    def __init__(self):
        self.client = GatewayClient("box")
    @property
    def live(self): return self.client.live
    def file_bundle(self, bundle: dict) -> dict:
        verdict = bundle.get("verdict", {}).get("verdict", "HOLD")
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        name = f"{stamp}-{verdict}-{uuid.uuid4().hex[:6]}.json"
        content = json.dumps(bundle, indent=2).encode()
        if self.live:
            try:
                folder_id = self._ensure_folder(verdict)
                boundary = "gatekeeper" + uuid.uuid4().hex
                attrs = json.dumps({"name": name, "parent": {"id": folder_id}})
                raw = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"attributes\"\r\n\r\n{attrs}\r\n"
                       f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{name}\"\r\n"
                       f"Content-Type: application/json\r\n\r\n").encode() + content + f"\r\n--{boundary}--\r\n".encode()
                res = self.client.request("POST", "2.0/files/content", raw=raw,
                                          content_type=f"multipart/form-data; boundary={boundary}")
                entries = res.get("entries") or [res]
                fid = entries[0].get("id", "")
                return {"mode": "box-connector", "folder": f"Gatekeeper/{verdict}",
                        "file": name, "box_file_id": fid,
                        "link": f"https://app.box.com/file/{fid}" if fid else ""}
            except Exception as e:
                bundle = {**bundle, "_box_error": str(e)}  # degrade honestly
                content = json.dumps(bundle, indent=2).encode()
        dest = LOCAL / "Gatekeeper" / verdict
        dest.mkdir(parents=True, exist_ok=True)
        (dest / name).write_bytes(content)
        return {"mode": "local-mock", "folder": f"Gatekeeper/{verdict}", "file": name,
                "link": str(dest / name)}
    def _ensure_folder(self, verdict: str) -> str:
        # Find-or-create Gatekeeper/<verdict> under root (id 0).
        def find(parent, name):
            res = self.client.request("GET", f"2.0/folders/{parent}/items?limit=1000")
            for e in res.get("entries", []):
                if e.get("type") == "folder" and e.get("name") == name:
                    return e["id"]
            res = self.client.request("POST", "2.0/folders",
                                      {"name": name, "parent": {"id": str(parent)}})
            return res["id"]
        return find(find("0", "Gatekeeper"), verdict)
