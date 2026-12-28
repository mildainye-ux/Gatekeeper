# Gatekeeper — 60-second demo script

Prep: live Sprite URL open, three findings ready to paste (CLI equivalents:
`python3 cli.py check --demo weak|dup|strong`), Box folder open in a tab.

- **0–8s Hook:** "I lead a bug-bounty team. This agent vets our findings —
  and it holds zero API keys." Show the Sprite URL + Gatekeeper UI.
- **8–22s Weak finding:** paste "Version banner exposed, Critical!" →
  gate fires: no demonstrated impact, recon-only → **DROP**, severity
  downgraded critical → info on screen.
- **22–40s Money shot:** paste the strong IDOR invoice finding → gate
  passes… but Pinecone memory lights up: near-duplicate of a finding closed
  as **Duplicate** → verdict **HOLD**. "Duplicate memory just saved us a
  wasted submission."
- **40–52s Submit + file:** paste the genuinely new variant → **SUBMIT** →
  click *File evidence bundle to Box* → bundle lands in
  `Gatekeeper/SUBMIT/`, Box link shown.
- **52–60s Zero-key proof:** open `/connected`: Box + Pinecone `connected`
  via gateway, "no Authorization header, no key on this machine — grep the
  repo." End card: Gatekeeper, Sprite URL, repo link.

Post copy: "Gatekeeper 🎄 my bug-bounty triage agent lives on a Fly Sprite,
vets findings against my own history in Pinecone, files evidence to Box —
and holds zero API keys, because Sprites connectors keep them off the
machine. Built for Hack-mas. @flydotio [demo] [repo]"

Submission description: "Gatekeeper is a personal bug-bounty triage agent
running on a Fly.io Sprite: it runs candidate findings through a
7-question reporting gate, checks them for duplicates against past findings
in Pinecone, and files evidence bundles to Box. Both services are reached
only through Sprites connectors, so no credential ever exists on the Sprite
that handles vulnerability reports."
