# CLAUDE.md — Hybrid-AI NetOps & Optical Self-Healing (HACK-Z 2026)

Out-of-band autonomous NetOps: watches optical telemetry on a 4-tower ring, tells fiber faults from
congestion, and performs verified closed-loop recovery. Read @PRD.md (contract + scope), @TASKS.md
(checklist) and @TEAM.md (who owns what, workflow) before coding.

## Operating mode
**OPERATING MODE: AUTONOMOUS ON COMMAND.**
Wait for my explicit task prompt before creating or modifying files. Once I give you a task, execute it end-to-end without stopping to ask follow-up questions or confirmation prompts.

## Core rule (never violate)
- Modules talk ONLY through the JSON shapes in PRD.md and deterministic Python functions.
- The LLM never touches the network: it can only call the 4 tools in `guardrails.py` via `call_tool`.
- Nothing blocks live packet flow or issues raw/unverified router commands.

## Stack
Python 3.11+, Streamlit UI, pytest, ruff. Tier-1: rules (+ optional Gemini Flash). Tier-2: Claude tool-use
with a deterministic planner fallback. Install: `make install`.

## Layout — one owner per file (see TEAM.md)
| File | Owner | Role |
|---|---|---|
| `simulator.py` | Track 1 | ring topology, faults, telemetry math, rollback-able state |
| `agent.py` | Track 2 | Tier-1 screen, Tier-2 prompt/tools/loop, deterministic planner |
| `guardrails.py` | Track 3 | 4 safe actions, dual-path lockout, <1% verify, rollback, anti-flap |
| `main.py` | Track 4 | Streamlit dashboard |
| `orchestrator.py` | shared (PR + 1 review) | poll -> Tier-1 -> once-per-incident Tier-2 thread |
Also: `fixtures/` (frozen contract examples), `scripts/`, `tests/`, `DEMO.md` (runbook/pitch).

## Commands
`make check` (lint+tests, = CI) · `make run` (live) · `make demo` (offline-safe, FORCE_MOCK_AI) · `make fixtures`

## Conventions
- snake_case, type hints, small pure functions. Optical units: dBm; latency ms; loss/util percent.
- Every tool returns `{ok, action, details, verified, rolled_back}`; never raise into the agent loop.
- Changing any JSON shape = edit PRD.md + `make fixtures` + keep `tests/test_contract.py` green, same PR.
- Add tests with every behavior change. Scenario tests live in `tests/test_scenarios.py`.

## Hard constraints
- Never hardcode or commit keys; use `.env` (see `.env.example`). Never commit `.env`.
- Every external AI/network call needs a timeout AND a fallback; the demo must survive Wi-Fi loss.
- Never reroute onto a down/saturated backup (lockout + verify + rollback already enforce this).
- Each incident is handled once (no route flapping). Don't weaken `orchestrator._handled`.
- Code freeze Sat hour 10.5: after that, bug fixes only.

## Git workflow
- `main` is always runnable and green. Branch per task: `feat/<track>-<thing>`; merge via PR when `make check` passes.
- Commit small and often; rebase on `main` before opening a PR; merge at least every 2 hours.
- Don't edit another track's file without telling them in chat; additive edits only.
