#!/usr/bin/env python3
"""Gatekeeper — bug-bounty triage agent that holds no keys. Stdlib only."""
from __future__ import annotations
import html, json, os, sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from gate import Finding, assess
from memory import Memory
from archive import Archive
import connectors

DB = Path(os.environ.get("GATEKEEPER_DB", Path(__file__).parent / "gatekeeper.db"))
memory, archive = Memory(), Archive()

def db():
    c = sqlite3.connect(DB)
    c.execute("CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, ts TEXT DEFAULT CURRENT_TIMESTAMP, title TEXT, verdict TEXT, severity TEXT, bundle TEXT)")
    return c

def check(payload: dict) -> dict:
    f = Finding(title=payload.get("title", ""), target=payload.get("target", ""),
                description=payload.get("description", ""),
                claimed_severity=payload.get("claimed_severity", "medium"),
                in_scope=payload.get("in_scope", True) not in (False, "false", "0", ""),
                authorized=payload.get("authorized", True) not in (False, "false", "0", ""))
    dup = memory.top_duplicate(f.title + " " + f.description)
    v = assess(f, dup)
    bundle = {"finding": f.__dict__, "verdict": v.to_dict(),
              "duplicate_hits": memory.search(f.title + " " + f.description)}
    with db() as c:
        c.execute("INSERT INTO history(title,verdict,severity,bundle) VALUES(?,?,?,?)",
                  (f.title, v.verdict, v.assessed_severity, json.dumps(bundle)))
    return bundle

PAGE = """<!doctype html><html><head><meta charset=utf-8><title>Gatekeeper 🎄</title>
<style>body{font-family:system-ui;max-width:820px;margin:2rem auto;padding:0 1rem;background:#0d1f16;color:#e8f5e9}
.card{background:#14301f;border:2px solid #c62828;border-radius:14px;padding:1.2rem;margin:1rem 0}
input,textarea,select{width:100%;padding:.6rem;margin:.3rem 0;border-radius:8px;border:1px solid #555}
button{background:#c62828;color:#fff;border:0;padding:.7rem 1.4rem;border-radius:8px;font-size:1rem;cursor:pointer}
.SUBMIT{color:#69f0ae}.HOLD{color:#ffd54f}.DROP{color:#ff8a80}pre{white-space:pre-wrap;background:#08130c;padding:1rem;border-radius:8px}
a{color:#a5d6a7}</style></head><body>
<h1>🎄 Gatekeeper</h1><p>The bug-bounty triage agent that handles secrets and <b>holds none</b> —
Pinecone is reached only through a Sprites connector; Box filing is local-mock until Box connects. <a href=/connected>Zero-key proof</a> · <a href=/history>History</a></p>
<div class=card><form method=post action=/check>
<input name=title placeholder="Finding title" required>
<input name=target placeholder="Target (in scope)">
<textarea name=description rows=6 placeholder="Description, impact, PoC steps (own test accounts only)"></textarea>
<select name=claimed_severity><option>info<option>low<option selected>medium<option>high<option>critical</select>
<label><input type=checkbox name=in_scope value=1 checked style=width:auto> In scope</label>
<label><input type=checkbox name=authorized value=1 checked style=width:auto> Authorized testing</label><br><br>
<button>Run the gate</button></form></div>
{result}</body></html>"""

def page(result=""):
    return PAGE.replace("{result}", result)

def render(bundle=None):
    if not bundle: return page("")
    v = bundle["verdict"]
    qs = "".join(f"<li>{'✅' if q['passed'] else '❌'} {html.escape(q['question'])}<br><small>{html.escape(q['detail'])}</small></li>" for q in v["questions"])
    dup = v.get("duplicate") or {}
    dup_html = (f"<p>🧠 Duplicate memory: <b>{dup.get('similarity',0):.0%} similar</b> to "
                f"“{html.escape(str(dup.get('title','')))}” — outcome <b>{html.escape(str(dup.get('outcome','')))}</b> "
                f"({html.escape(str(dup.get('date','')))}, via {html.escape(str(dup.get('source','')))})</p>") if dup else ""
    result = f"""<div class=card><h2 class={v['verdict']}>{v['verdict']}</h2>
<p>Claimed {v['claimed_severity']} → assessed <b>{v['assessed_severity']}</b> · gate {v['score']}/7</p>
{dup_html}<ul>{qs}</ul><pre>{html.escape(chr(10).join(v['reasons']))}</pre>
<form method=post action=/file><input type=hidden name=bundle value='{html.escape(json.dumps(bundle), quote=True)}'>
<button>📦 File evidence bundle to Box</button></form></div>"""
    return page(result)

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send_body(self, body, ctype="text/html; charset=utf-8", code=200):
        b = body.encode() if isinstance(body, str) else body
        self.send_response(code); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        p = urlparse(self.path).path
        if p == "/": self.send_body(render())
        elif p == "/connected":
            s = connectors.status()
            self.send_body(page(f"<div class=card><h2>🔐 Zero-key proof</h2><pre>{html.escape(json.dumps(s, indent=2))}</pre>"
                "<p>No Authorization header is sent by this code and no provider key exists on this machine; "
                "the Sprites gateway attaches credentials off-Sprite.</p></div>"))
        elif p == "/history":
            with db() as c: rows = c.execute("SELECT ts,title,verdict,severity FROM history ORDER BY id DESC LIMIT 50").fetchall()
            items = "".join(f"<li>{html.escape(str(r[0]))} — <b class={r[2]}>{r[2]}</b> {html.escape(r[1])} ({r[3]})</li>" for r in rows)
            self.send_body(page(f"<div class=card><h2>History</h2><ul>{items or '<li>empty</li>'}</ul></div>"))
        elif p == "/health": self.send_body('{"ok":true}', "application/json")
        else: self.send_body("not found", code=404)
    def do_POST(self):
        p = urlparse(self.path).path
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if "application/json" in self.headers.get("Content-Type", ""):
            payload = json.loads(raw or b"{}")
        else:
            payload = {k: v[0] for k, v in parse_qs(raw.decode()).items()}
            for k in ("in_scope", "authorized"):
                payload[k] = payload.get(k) == "1"
        if p in ("/check", "/api/check"):
            bundle = check(payload)
            if p == "/api/check": self.send_body(json.dumps(bundle), "application/json")
            else: self.send_body(render(bundle))
        elif p in ("/file", "/api/file"):
            bundle = json.loads(payload["bundle"]) if isinstance(payload.get("bundle"), str) else payload
            filed = archive.file_bundle(bundle)
            if p == "/api/file": self.send_body(json.dumps(filed), "application/json")
            else: self.send_body(page(f"<div class=card><h2>📦 Filed</h2><pre>{html.escape(json.dumps(filed, indent=2))}</pre></div>"))
        else: self.send_body("not found", code=404)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    print(f"Gatekeeper on :{port} mock={connectors.mock_mode()}")
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
