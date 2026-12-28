#!/bin/sh
# Deploy Gatekeeper to a Fly.io Sprite. Run only after Na-yan's Fly account
# exists, spend limit is set, and Box+Pinecone connectors are granted to the
# gatekeeper Sprite in the dashboard (deny-by-default: grant + Save!).
set -eu
SPRITE="${SPRITE:-gatekeeper}"
fly sprites create "$SPRITE" --skip-console --label hackmas || true
# Copy code in (adjust if flyctl file-push syntax differs; check --help).
for f in app.py gate.py connectors.py memory.py archive.py cli.py; do
  fly sprites file push -s "$SPRITE" "$f" "/home/sprite/gatekeeper/$f" || \
    fly sprites exec -s "$SPRITE" -- sh -c "mkdir -p ~/gatekeeper/seed"
done
fly sprites file push -s "$SPRITE" seed/findings.json /home/sprite/gatekeeper/seed/findings.json || true
# Verify connectors from inside, seed Pinecone, register HTTP service.
fly sprites exec -s "$SPRITE" -- sprite-env connectors find box --json
fly sprites exec -s "$SPRITE" -- sprite-env connectors find pinecone --json
fly sprites exec -s "$SPRITE" -- sh -c 'cd ~/gatekeeper && MOCK=0 python3 cli.py seed'
fly sprites exec -s "$SPRITE" -- sh -c 'cd ~/gatekeeper && sprite-env service register http --port 8080 -- env MOCK=0 python3 app.py'
fly sprites config update "$SPRITE" --url-auth public || true
echo "Open the sprites.app URL for $SPRITE and check /connected"
