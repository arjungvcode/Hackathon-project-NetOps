# PRD — Autonomous Hybrid-AI NetOps & Optical Self-Healing

## Demo journey (what judges see, 60s)
1. Dashboard shows a healthy 4-tower ring: Rx dBm meters, latency, load, green badges.
2. A judge presses a fault button. Metrics go red live; Tier-1 flags it within ~1s.
3. Tier-2 reasons on screen, calls guardrail tools, post-fix loss is verified <1% (or rolled back + escalated),
   and a plain-English RCA card tells the crew exactly which span, what readings, what to do.

## In scope (MVP)
Simulator with 4 faults · Tier-1 detector · Tier-2 tool-use agent · 4 guarded actions with lockout/verify/rollback ·
live dashboard (topology, meters, reasoning+tool log, RCA cards, fault buttons, judge scenarios).
## Out of scope
Real routers/SNMP/SSH, auth/roles, database, multi-user, real paging/SMS, historical analytics, extra fault types.

## Judge scenarios — required outcome (each must pass 5x in a row; enforced by tests/test_scenarios.py)
| Scenario | Faults | Expected agent behaviour | End status | Worst loss |
|---|---|---|---|---|
| Clean Fiber Snap | cut L2-3 (Rx -40 dBm) | reroute L2-3->L4-1, verify, splice alert | MITIGATED | <1% |
| Traffic Surge Only | surge on primaries | QoS on each congested link (no reroute), qos alert | MITIGATED | <1% |
| Degraded/Bent Fiber | bent L2-3 (Rx ~-19.5, CRC 6%) | reroute, verify, splice alert | MITIGATED | <1% |
| Saturated Backup | cut L2-3 + backup 92% | reroute REFUSED/rolled back (74% loss), no retry, escalate | ESCALATED | stays 100% on span (honest) |
Plus overlap: cut + surge => QoS on backup first, then reroute => MITIGATED.

## CONTRACT v1 (LOCKED — change only via PR touching this file, fixtures/, tests/test_contract.py)
Telemetry snapshot — `simulator.get_snapshot()`, examples in `fixtures/*.json`:
```json
{ "timestamp": "ISO8601", "scenario": "healthy | fiber_cut | bent_fiber | traffic_surge | saturated_backup | a+b",
  "towers": [{ "id": "T1", "tx_dbm": -3.0, "rx_dbm": -8.5, "crc_error_rate": 0.0001, "packet_loss_pct": 0.0,
               "latency_ms": 4.2, "load_pct": 38, "status": "ok|mitigated|warn|critical" }],
  "links":  [{ "id": "L1-2", "from": "T1", "to": "T2", "role": "primary|backup", "state": "up|degraded|down",
               "utilization_pct": 40.0, "rx_dbm": -8.5, "crc_error_rate": 0.0001, "packet_loss_pct": 0.0,
               "latency_ms": 4.2, "rerouted": false, "qos_policy": null }] }
```
Topology: ring T1-T2-T3-T4; primary L1-2, L2-3, L3-4; backup L4-1 (T4-T1).
Faults (`simulator.inject_fault(fault, link=None)`): `fiber_cut`(Rx -40) `bent_fiber`(Rx -19.5, CRC .06) `traffic_surge`(util 105) `saturated_backup`(92%).
Tier-1 — `agent.tier1_screen(snapshot)`:
`{"anomaly":bool,"suspected_cause":"fiber|congestion|unknown","affected":["L2-3"],"confidence":0-1,"findings":[{"link":"L2-3","kind":"cut|bent|congestion"}],"source":"rules|gemini+rules"}`
Tools — only via `guardrails.call_tool(name, args)`, every result `{ok, action, details, verified, rolled_back}`:
- `get_topology_health()`  - `reroute_traffic(from_link, to_link)` primary->backup only
- `apply_qos_policy(link, policy)` policy `prioritize_critical|rate_limit_bulk`
- `dispatch_field_alert(tower_span, readings, action_needed)` action_needed `splice|qos|power`
  -> `details.card`: `{title, severity, span, readings, summary, crew_instruction, action_needed, ts}`
Agent log entries (`orchestrator.tick()["log"]`): `{ts, step: incident|reasoning|tool_call|tool_result|rca, ...}`
UI state — `orchestrator.tick()` -> `{snapshot, tier1, status: HEALTHY|ANOMALY|RESOLVING|MITIGATED|ESCALATED, log, alerts, running}`
Physics rules both Track 1 and 3 rely on: loss>=1% means failing; reroute adds the span's offered load to backup;
QoS relieves 25 util points; verification threshold is `guardrails.LOSS_LIMIT_PCT = 1.0`.
