# CARPILLARY-001 — held exact-source capability lookup

Experimental stack on BRANCH-DECK-005. Save the opted-in `/api/branches/radar` response to `radar.json`. Create `declarations.json` with schema `capillary.declarations/1` and a `capabilities` array of objects containing `id`, `repo`, `branch`, and exact 40-character `commit`.

Run `python3 -m static_workbench.capillary --goal branch-circulation --radar radar.json --declarations declarations.json`.

A unique declaration matching a complete observed branch at the same commit yields `HELD_EXACT_SOURCE_CANDIDATE`; otherwise a specific HOLD is returned. The deterministic SHA-256 receipt records coverage and provenance. Cached observations are not live Git verification. Operator declarations are unverified claims, not source-owner contracts. No network, execution, installation, merge, adoption or effect authority. Branch Deck worktrees are not security sandboxes.

Next: source-owned TEACHME contracts and independent CANNON replay.
