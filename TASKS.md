# TASKS — mark `[x]` only when the "Done when" is verified. One track = one owner.

## Phase 1 — 40% gate (Dec 10 18:00 → Dec 11, sync 21:00–22:00)
- [ ] ALL: Lock JSON contract in PRD.md (Dec 10, 6–7 PM). Done when: all 4 sign off in repo.
- [x] T1 simulator: 4-tower graph + healthy telemetry loop. Done when: `get_snapshot()` matches contract.
- [x] T1: clean-cut (Rx -40 dBm) + traffic-surge faults, sample JSON exported. Done when: Tracks 2–4 consume it.
- [ ] T2 agent: env/API keys + Tier-1 Gemini screen on mock JSON. Done when: flags anomalies on fixtures. — rules + mock path DONE; live Gemini call UNVERIFIED (needs key)
- [ ] T2: Tier-2 Claude system prompt + 4 tool defs; verified against T1 snapshots. — deterministic planner DONE+tested; live Claude loop UNVERIFIED (needs key)
- [x] T3 guardrails: scaffold 4 functions. Done when: contract-shaped returns.
- [x] T3: dual-path lockout + unit tests vs simulator states. Done when: `pytest` green.
- [x] T4 main: base dashboard (4 towers, dBm meters, badges) with mock data.
- [x] T4: live 1s polling + 4 fault buttons (Snap Fiber, Bend Cable, Flood Traffic, Reset).
- [ ] SYNC Dec 11 9–10 PM: merge all, sim→UI live, Tier-1 triggers, freeze baseline. Done when: tagged `phase1-freeze`.

## Phase 2 — Dec 12 (12h)
- [ ] Block 1 (h0–4): bent-fiber + 92% saturated backup (T1); live Tier-2 loop (T2); <1% loss verify + rollback (T3); live reasoning/tool log (T4).
- [ ] Block 2 (h4–8): overlapping-fault stress, zero route flapping (T1,T3); plain-English RCA cards w/ tower span, readings, crew action (T2,T4).
- [ ] Block 3 (h8–10.5): run all 4 judge scenarios 5x each. CODE FREEZE at h10.5.
- [ ] Block 4 (h10.5–12): 60s pitch, live judge fault demo, local screen-recording backup, README.md.
