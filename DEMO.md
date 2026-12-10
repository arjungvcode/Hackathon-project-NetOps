# DEMO.md — pitch, judge runbook, failure playbook

## 60-second pitch (fill owner/timing at rehearsal)
0:00 Problem: optical faults and congestion look alike; wrong fix = outage. NOC humans are slow at 3 AM.
0:10 Show healthy ring. "Our AI watches Tx/Rx dBm, CRC, loss, latency on 4 towers — out-of-band, never in the packet path."
0:20 Press **Snap Fiber**. Rx drops to -40 dBm. Tier-1 flags it in a second.
0:30 Point at reasoning log: Claude calls reroute -> guardrails verify <1% loss -> else auto-rollback.
0:45 RCA card: exact span, readings, crew instruction (splice vs QoS vs power).
0:55 "Now you try" — invite a judge to press Flood Traffic / Bend Cable / Saturate Backup.
Closing line: "Autonomy with guardrails: the AI can only do four safe, verified, reversible things."

## What judges will see per scenario (must match PRD table)
Clean Fiber Snap -> MITIGATED · Traffic Surge Only -> MITIGATED, no reroute · Degraded/Bent -> MITIGATED ·
Saturated Backup -> ESCALATED: reroute rolled back (74% loss), crew alerted. Say it proudly: the guardrail saved the network.
Always press **Reset** between runs and wait for HEALTHY.

## Pre-demo checklist (Sat, and again 30 min before judging)
- [ ] `git pull` main, `make check` green
- [ ] keys in .env, ONE live run succeeds (`make run`), log shows Claude tool calls
- [ ] `make demo` (offline mode) also works — this is the fallback
- [ ] screen recording of a full successful run saved locally + on phone
- [ ] laptop charged, display scaling checked, notifications off, browser zoom 100-110%

## Failure playbook
| Symptom | Do |
|---|---|
| Venue Wi-Fi drops / API slow | Stop, `Ctrl+C`, `make demo` (mock AI, identical UI). Say nothing; it behaves the same. |
| Dashboard frozen | Press Reset; if still stuck, refresh browser; else restart `make demo` (10s). |
| Judge breaks something weird | Reset, then run a named scenario from the sidebar. |
| Everything dies | Play the screen recording; offer a live run after. |
