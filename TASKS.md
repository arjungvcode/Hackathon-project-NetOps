# TASKS — Thu 8 PM -> Sat 8 AM: reach >=80% (36h). Mark [x] only when "Done when" is verified.

## Progress meter (weights sum to 100; update the % in standup)
| Block | Wt | Status |
|---|---|---|
| Core logic: simulator, guardrails, planner, orchestrator + 52 tests | 30 | DONE (branch feat/core-loop) |
| Base dashboard (topology, meters, log, RCA cards, fault buttons) | 10 | DONE |
| Foundation: contract v1, fixtures, CI, Makefile, docs | 5 | DONE (this PR) |
| **= baseline** | **45%** | |
| A. Live AI verified (Gemini + Claude, timeouts, fallback) | 12 | [ ] |
| B. Demo-proofing (demo mode, seed data, concurrency, error toasts) | 6 | [ ] |
| C. UI polish (loading/empty states, animation, responsive, keyboard) | 7 | [ ] |
| D. RCA/crew-card quality + reasoning readability | 5 | [ ] |
| E. Stress/edge tests (overlaps, rapid clicks, repeat runs) | 5 | [ ] |
| F. Deploy + judge-ready README + screenshots/GIF | 5 | [ ] |
| **= pre-hackathon target** | **85%** (>=80 even if one block slips) | |
| G. Sat: pitch script + rehearsal x3 + screen-recording backup | 8 | [ ] |
| H. Sat: 5x judge scenarios on final build + freeze | 4 | [ ] |
| I. Sat: field hardening with fresh eyes | 3 | [ ] |

## Gate 0 — tonight, first 30 min (blocks everything else)
- [ ] ALL: confirm with organizers that pre-event code is allowed (if not, keep this repo private & ask what to do)
- [ ] ALL: claim a track in TEAM.md; clone, `make install`, `make check` green, `make demo` opens
- [ ] Merge `feat/core-loop` + foundation to `main` (one reviewer) so everyone shares one baseline

## Track tasks (each ends with `make check` green + PR)
**Track 1 — simulator.py** (A,E)
- [ ] Add jitter/noise toggle (off in tests) so live meters feel alive; keep deterministic default. Done: tests untouched.
- [ ] Scenario edge cases: cut on L1-2/L3-4, bent on each span, cut+bent overlap, backup-down case. Done: scenario tests added.
- [ ] Document physics constants in PRD if changed; `make fixtures`.
**Track 2 — agent.py** (A,D)
- [ ] Put keys in .env; run one real Gemini + one real Claude incident; fix prompt/schema issues. Done: log shows source `gemini+rules` and Claude tool calls.
- [ ] Timeouts + graceful fallback verified by unplugging network / bad key. Done: planner takes over, UI never errors.
- [ ] Make RCA wording judge-friendly (tower span, readings, crew action). Done: 4 scenarios read well in DEMO.md.
**Track 3 — guardrails.py** (E)
- [ ] Property tests: random fault sequences never leave both paths down and never flap. Done: new tests green.
- [ ] Concurrency test (click during agent run). Done: no corrupted state.
**Track 4 — main.py** (B,C,F)
- [ ] Loading/empty states, toasts, responsive layout, keyboard shortcuts (1-5 = faults, R = reset). Done: screenshot review.
- [ ] "Demo mode" sidebar toggle (mock AI) + seed button to replay the 4 judge scenarios. Done: works offline.
- [ ] Deploy (Streamlit Community Cloud or Render), README with pitch/screens/3-step run. Done: public URL works.
**Pitch owner (TBD)** (G)
- [ ] Fill DEMO.md script + owners; schedule 3 rehearsals.

## Checkpoints (post a 3-line status in chat: % / blocked / next)
- Thu 11:30 PM: Gate 0 done, A started on all tracks -> target 55%
- Fri 2 PM: A,B done -> 70%
- Fri 9 PM: C,D,E done, deploy up -> 80-85%  | merge freeze Fri 11 PM, then sleep
- Sat 8 AM: `make check` green on main, `make demo` verified, keys loaded on demo laptop
