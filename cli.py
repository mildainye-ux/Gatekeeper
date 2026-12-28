#!/usr/bin/env python3
"""CLI: check / seed / status / history. Mock mode by default (MOCK=1)."""
import argparse, json, sys
from gate import Finding, assess
from memory import Memory
from archive import Archive
import connectors

DEMOS = {
 "weak": Finding("Version banner exposed on nginx, Critical!", "example.test",
                 "Server header shows version banner exposed. Missing security header.", "critical"),
 "dup": Finding("IDOR invoice download exposes other user billing PDF", "example-shop.test",
                "Changing invoice id in download endpoint returns another user invoice PDF with personal data. Reproduced with two test accounts, curl request and response.", "high"),
 "strong": Finding("Stored XSS in tenant announcement banner executes for other tenant admins", "saas.example.test",
                   "Stored xss payload in announcement runs in other tenant admin browser, unauthorized session action possible. Reproduced poc with two test accounts, screenshot and curl request.", "high"),
}

def run_check(f, do_file=False):
    mem = Memory()
    dup = mem.top_duplicate(f.title + " " + f.description)
    v = assess(f, dup)
    bundle = {"finding": f.__dict__, "verdict": v.to_dict(),
              "duplicate_hits": mem.search(f.title + " " + f.description)}
    print(json.dumps(bundle, indent=2))
    if do_file:
        print(json.dumps(Archive().file_bundle(bundle), indent=2))
    return bundle

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check"); c.add_argument("--demo", choices=DEMOS); c.add_argument("--title"); c.add_argument("--target", default="")
    c.add_argument("--description", default=""); c.add_argument("--severity", default="medium"); c.add_argument("--file", action="store_true")
    sub.add_parser("seed"); sub.add_parser("status"); sub.add_parser("demo")
    a = ap.parse_args()
    if a.cmd == "check":
        f = DEMOS[a.demo] if a.demo else Finding(a.title or "", a.target, a.description, a.severity)
        run_check(f, a.file)
    elif a.cmd == "demo":
        for name, f in DEMOS.items():
            print(f"\n=== {name} ==="); run_check(f, do_file=(name == "strong"))
    elif a.cmd == "seed": print(json.dumps(Memory().seed_remote(), indent=2))
    elif a.cmd == "status": print(json.dumps(connectors.status(), indent=2))
