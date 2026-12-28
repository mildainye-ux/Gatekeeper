# Gatekeeper 🎄 — the bug-bounty triage agent that holds no keys

**Live demo:** https://gatekeeper-capvq.sprites.app

Built for **Fly.io Hack-mas** (26 Dec 2026 – 1 Jan 2027). I lead a small
bug-bounty team; every candidate finding gets vetted before it submits.
Gatekeeper is that vetting, as a personal agent on a Fly.io **Sprite**:

1. **7-question gate** — demonstrated harm? genuinely private credential?
   more than recon? complete chain? honest severity? duplicate-checked?
   in scope + authorized? Verdict: **SUBMIT / HOLD / DROP**, with reasons and
   severity downgrades shown.
2. **Duplicate memory (Pinecone connector)** — semantic search against past
   findings (seeded with 30 synthetic examples) surfaces "87% similar to a
   finding closed as Duplicate" *before* you waste a submission.
3. **Evidence filing** — one click files the bundle (finding + gate answers
   + duplicate check + verdict) into `Gatekeeper/<verdict>/`. Box connector
   supported; live demo currently uses labelled local-mock filing because Box
   signup required a business email. HOLD items are kept, never deleted.
4. **Zero-key proof** — `/connected` shows connector discovery and asserts
   what the tests enforce: **no `Authorization` header is ever sent by this
   code and no provider key exists on the Sprite.** Pinecone and Box are
   reached only through Sprites connectors; Fly attaches credentials
   off-Sprite. Prompt-inject it, dump its env, read its code — there is no
   credential to steal. That is exactly the property you want for a machine
   that touches vulnerability reports.

The method is from my team's real practice; the implementation was written
fresh during Hack-mas. Python 3 stdlib only — no dependencies, no LLM, no
per-call model cost. Deterministic brain + Pinecone hosted embedding.

## Run locally (mock mode, no accounts)

```sh
MOCK=1 python3 app.py            # http://localhost:8080
MOCK=1 python3 cli.py demo       # weak→DROP, duplicate→HOLD, strong→SUBMIT+file
MOCK=1 python3 -m unittest discover -s tests -v
```

Mock mode swaps gateway calls for a local keyword-similarity memory and a
local `archive_local/` folder, honestly labelled `local-mock` in every result.

## Run live on a Sprite

1. Create the Sprite: `fly sprites create gatekeeper --skip-console --label hackmas`
2. In the Fly dashboard, add **Box** (OAuth) and **Pinecone** (BYOK) connectors.
   Grant access to this Sprite only (label `hackmas` or name prefix
   `gatekeeper`) and **Save** — connectors deny all Sprites by default.
3. Create a Pinecone index `gatekeeper-findings` with integrated embedding;
   seed it from inside the Sprite: `MOCK=0 python3 cli.py seed`
4. Push this folder to the Sprite and register the service:
   `sprite-env service register http --port 8080 -- python3 app.py`
   with `MOCK=0` (see `scripts/deploy-sprite.sh`).
5. Open `/connected` — both providers should read `connected` via gateway
   discovery (`sprite-env connectors find box|pinecone --json`), or set
   `BOX_GATEWAY_BASE_URL` / `PINECONE_GATEWAY_BASE_URL` from that discovery.

Connector API paths follow each connector's `usage_snippet` at deploy time;
if a partner connector cannot be set up, the affected feature degrades to
the local fallback and results say so (`local-mock`), never silently faked.

## Safety scope

No live target testing, no submission to any bounty program, seed data is
synthetic (`*.example.test`), no real findings or PII. Gatekeeper only vets
candidates a human already found within an authorized program's scope.

## Layout

`app.py` web UI + API · `gate.py` rules engine · `connectors.py` gateway
client (no auth header, ever) · `memory.py` Pinecone/mock duplicate search ·
`archive.py` Box/mock filing · `cli.py` · `seed/findings.json` ·
`tests/` (gate cases, flow, no-keys assertion) · `DEMO.md` 60s script.
