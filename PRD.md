# PRD — Autonomous Hybrid-AI NetOps & Optical Self-Healing Module

## Problem & demo journey (what judges see)
1. Dashboard shows a healthy 4-tower network: Tx/Rx dBm meters, latency, load, green badges.
2. A judge presses a fault button (Snap Fiber / Bend Cable / Flood Traffic). Metrics degrade live.
3. Tier-1 flags the anomaly; Tier-2 Claude reasons on screen, calls guardrail tools (reroute / QoS / field alert),
   post-fix check confirms packet loss < 1% (else auto-rollback), and a plain-English RCA dispatch card appears.

## In scope (MVP)
1. Optical simulator: 4 towers, Tx/Rx dBm, CRC error rate, packet loss, latency, load; fault states.
2. Tier-1 fast anomaly detector (Gemini Flash) over telemetry JSON.
3. Tier-2 Claude tool-use loop that distinguishes fiber degradation vs. congestion.
4. Four safe actions with dual-path lockout, post-fix verification, auto-rollback.
5. Dashboard: topology, meters, badges, fault buttons, live AI reasoning + tool-call log, RCA field-alert cards.

## Out of scope
No real routers/SNMP/SSH, no auth/roles, no database, no multi-user, no real paging/SMS,
no historical analytics, no extra fault types beyond the 4 judge scenarios.

## Judge scenarios (each must pass 5x consecutively)
Clean Fiber Snap · Traffic Surge Only · Degraded/Bent Fiber · Saturated Backup (92%)

## Contracts (DRAFT — lock in the Dec 10 6:00–7:00 PM session, then edit only via PRD commits)
Telemetry snapshot (`simulator.get_snapshot()`):
```json
{ "timestamp": "2026-12-12T09:00:00Z", "scenario": "healthy",
  "towers": [{ "id": "T1", "tx_dbm": -3.0, "rx_dbm": -8.5, "crc_error_rate": 0.0001,
               "packet_loss_pct": 0.0, "latency_ms": 4.2, "load_pct": 38, "status": "ok" }],
  "links": [{ "id": "L1-2", "from": "T1", "to": "T2", "role": "primary", "state": "up", "utilization_pct": 40 }] }
```
Links additionally carry (additive, optional for consumers): `rx_dbm, crc_error_rate, packet_loss_pct, latency_ms, rerouted, qos_policy`.
Tier-1 result: `{ "anomaly": true, "suspected_cause": "fiber|congestion|unknown", "affected": ["L1-2"], "confidence": 0.0-1.0, "findings": [{"link":"L1-2","kind":"cut|bent|congestion"}], "source": "rules|gemini+rules" }`
Tier-2 tool calls (all return `{ "ok": bool, "action": str, "details": {}, "verified": bool, "rolled_back": bool }`):
- `get_topology_health()` → current per-link/tower health
- `reroute_traffic(from_link, to_link)` — refused if it would down both paths
- `apply_qos_policy(link, policy)` — policy: `prioritize_critical|rate_limit_bulk`
- `dispatch_field_alert(tower_span, readings, action_needed)` — `action_needed`: `splice|qos|power`
Fault thresholds: clean cut Rx ≈ -40 dBm; surge = queue drops with normal optics; bend = high CRC + reduced Rx.
