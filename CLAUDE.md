# CLAUDE.md — Hybrid-AI NetOps & Optical Self-Healing (HACK-Z 2026)

Out-of-band autonomous NetOps: monitors optical telemetry across a 4-tower topology,
tells fiber degradation apart from congestion, and performs verified closed-loop recovery.
Read @PRD.md for scope + JSON contracts and @TASKS.md for the ordered checklist before coding.

## Core architectural rule (never violate)
- Modules talk ONLY via the JSON contracts in PRD.md and deterministic Python functions.
- Nothing may block live packet flow or issue raw/unverified router commands.
- The LLM never touches the network directly: it can only call the 4 functions in `guardrails.py`.

## Stack
- Python 3.11+, package manager: `uv` (fallback: pip + venv)
- UI: Streamlit (assumed; change here + PRD if the team picks otherwise)
- Tier-1 anomaly screen: Gemini Flash. Tier-2 reasoning/tool-use: Claude (Anthropic SDK)
- Tests: pytest

## Layout (one owner per file — avoid cross-edits)
| File | Track | Owns |
|---|---|---|
| `simulator.py` | 1 | 4-tower graph, optical telemetry, fault injection |
| `agent.py` | 2 | Tier-1 screen, Tier-2 prompt + tool definitions |
| `guardrails.py` | 3 | `get_topology_health`, `reroute_traffic`, `apply_qos_policy`, `dispatch_field_alert`, dual-path lockout |
| `main.py` | 4 | Dashboard, 1s polling, fault buttons, reasoning/tool-call log |
Tests live in `tests/test_<module>.py`. Mock data in `fixtures/*.json`.

## Commands
- Install: `uv sync` (or `pip install -r requirements.txt`)
- Run UI: `streamlit run main.py`
- Tests: `pytest -q`
- Lint: `ruff check .`

## Conventions
- snake_case, type hints, small pure functions; JSON keys snake_case.
- Every function returns the documented JSON shape; never change a shape without updating PRD.md in the same commit.
- Optical units: dBm for Tx/Rx; latency ms; loss/CRC as percent / rate.

## Hard constraints
- Never hardcode API keys; load from `.env` (see `.env.example`). Never commit `.env`.
- If Gemini/Claude/network fails, fall back to mock/rule-based output so the demo never dies.
- Dual-path lockout: never take primary AND backup path down simultaneously.
- Every action is verified after the fact (post-fix packet loss < 1%) or auto-rolled back.
- No new features after code freeze (Hour 10.5 of Dec 12).

## Git workflow
- `main` must always run. Branches: `feat/<track>-<thing>`. Small commits, merge every 1–2h.
- Update PRD.md whenever a contract changes, then push so teammates' sessions stay in sync.
