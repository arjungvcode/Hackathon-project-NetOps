# TEAM.md — how we work fast without colliding

## Tracks (claim by replacing the name; one person per row)
| Track | Owner | File | Backup reviewer |
|---|---|---|---|
| 1 Simulator | @TBD | simulator.py | Track 3 |
| 2 Agent/AI | @TBD | agent.py | Track 4 |
| 3 Guardrails | @TBD | guardrails.py | Track 1 |
| 4 UI/Deploy | @TBD | main.py | Track 2 |
Pitch owner: @TBD · Demo laptop owner (keys, offline mode, screen recording): @TBD

## Rules of the road
1. `main` is always green & runnable. Nobody pushes to main; branch -> `make check` -> PR -> 1 quick review (<10 min).
2. Own your file. Need a change in someone else's? Message them; or make an additive PR and tag them.
3. Contract changes are team events: announce, edit PRD.md + `make fixtures`, merge fast, everyone rebases.
4. Fresh Claude session per task; start it with the kickoff prompt below. `/compact` or restart after each merged PR.
5. Secrets: share keys by private chat only. `.env` never committed. One shared key set => watch rate limits, stagger live-AI testing.
6. Blocked >15 min? Say so in chat. Stuck on a decision? Pick the PRD default and move.

## Kickoff prompt (paste into Claude Code; swap N and the task)
> Read @CLAUDE.md @PRD.md @TASKS.md @TEAM.md. I own Track N. Plan mode first: give a 3-bullet plan for task "<task>",
> list any file outside my track you'd touch, then implement, run `make check`, and commit on branch feat/tN-<thing>.
> Never break Contract v1; add tests; add timeouts+fallbacks around anything external.

## Claude working agreement (what to tell your Claude)
- Extend, don't rewrite: existing modules are frozen APIs; add new functions/modules or minimal additive edits.
- Ask before: deleting/renaming files, touching .env/CI/config, swapping libraries, heavy installs, destructive git.
- Self-verify (`make check`, and start the app) before saying done; after 2 failed fixes, stop and ask.

## Cadence
Standup in chat at each checkpoint in TASKS.md. Merge to main at least every 2h. Merge freeze Fri 11 PM. Sleep.
Saturday: first 20 min = pull main, `make check`, `make demo`, load keys, screen-record a dry run.
