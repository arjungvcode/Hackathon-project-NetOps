"""Track 3 — the ONLY functions the LLM may call.

Every action is: validated -> dual-path-lockout checked -> applied atomically ->
verified (packet loss < 1% on the affected path) -> auto-rolled-back on failure.
Nothing here ever issues a raw router command; it only drives the simulator API.
"""
from __future__ import annotations

import threading
import time

import simulator as sim

LOSS_LIMIT_PCT = 1.0
RETRY_COOLDOWN_S = 15.0  # after a rolled-back reroute, refuse the same retry (anti-flap)
QOS_POLICIES = ("prioritize_critical", "rate_limit_bulk")
ACTIONS_NEEDED = ("splice", "qos", "power")
MAX_ALERTS_PER_SPAN = 5  # a looping model cannot flood the crew with cards

_lock = threading.RLock()
ALERTS: list[dict] = []
HISTORY: list[dict] = []
_failed_at: dict[tuple, float] = {}


def reset() -> None:
    with _lock:
        ALERTS.clear()
        HISTORY.clear()
        _failed_at.clear()


def _result(action: str, ok: bool, details: dict | None = None,
            verified: bool = False, rolled_back: bool = False) -> dict:
    res = {"ok": ok, "action": action, "details": details or {},
           "verified": verified, "rolled_back": rolled_back}
    with _lock:
        HISTORY.append({"action": action, "ok": ok, "verified": verified,
                        "rolled_back": rolled_back, "details": res["details"], "ts": time.monotonic()})
    return res


def _link(snap: dict, link_id: str) -> dict | None:
    return next((l for l in snap["links"] if l["id"] == link_id), None)


def dual_path_lockout(links: list[dict], downing: str) -> bool:
    """True when moving traffic off/taking down `downing` would leave NO working path:
    i.e. the opposite path group (primary vs backup) is already down."""
    by_id = {l["id"]: l for l in links}
    if downing not in by_id:
        return True
    role = by_id[downing]["role"]
    other = [l for l in links if l["role"] != role]
    return any(l["state"] == "down" for l in other)


def _worst_loss(link_ids: list[str]) -> float:
    snap = sim.get_snapshot()
    return max(_link(snap, i)["packet_loss_pct"] for i in link_ids)


def get_topology_health() -> dict:
    snap = sim.get_snapshot()
    faulty = [l["id"] for l in snap["links"] if l["state"] != "up"]
    congested = [l["id"] for l in snap["links"] if l["state"] == "up" and
                 (l["packet_loss_pct"] >= LOSS_LIMIT_PCT or l["utilization_pct"] > 90)]
    return _result("get_topology_health", True, {
        "scenario": snap["scenario"], "faulty_links": faulty, "congested_links": congested,
        "links": snap["links"], "towers": snap["towers"],
        "worst_loss_pct": max(l["packet_loss_pct"] for l in snap["links"])}, verified=True)


def reroute_traffic(from_link: str, to_link: str) -> dict:
    with sim.LOCK:
        snap = sim.get_snapshot()
        src, dst = _link(snap, from_link), _link(snap, to_link)
        if not src or not dst:
            return _result("reroute_traffic", False, {"reason": f"unknown link(s): {from_link}, {to_link}"})
        if src["role"] != "primary" or dst["role"] != "backup":
            return _result("reroute_traffic", False, {"reason": "can only reroute primary -> backup"})
        if src["state"] == "up":
            return _result("reroute_traffic", False, {"reason": f"optics on {from_link} are healthy; rerouting would "
                                                                "only move the traffic jam. Use apply_qos_policy."})
        if src["rerouted"]:
            return _result("reroute_traffic", True, {"from": from_link, "to": to_link,
                                                     "note": "already rerouted (no-op, no flapping)"}, verified=True)
        if dual_path_lockout(snap["links"], from_link) or dst["state"] == "down":
            return _result("reroute_traffic", False, {"reason": "DUAL-PATH LOCKOUT: backup path is down; "
                                                                  "refusing to take both paths out"})
        key = ("reroute", from_link, to_link)
        if time.monotonic() - _failed_at.get(key, -1e9) < RETRY_COOLDOWN_S:
            return _result("reroute_traffic", False, {"reason": "cooldown after rolled-back attempt"})
        saved = sim.export_state()
        sim.set_reroute(from_link, True)
        loss = _worst_loss([from_link, to_link])
        if loss < LOSS_LIMIT_PCT:
            return _result("reroute_traffic", True, {"from": from_link, "to": to_link,
                                                     "post_fix_loss_pct": loss}, verified=True)
        sim.import_state(saved)
        _failed_at[key] = time.monotonic()
        return _result("reroute_traffic", False, {"reason": f"post-fix loss {loss}% >= {LOSS_LIMIT_PCT}% "
                                                            "(backup cannot absorb the traffic)",
                                                  "post_fix_loss_pct": loss}, rolled_back=True)


def apply_qos_policy(link: str, policy: str) -> dict:
    if policy not in QOS_POLICIES:
        return _result("apply_qos_policy", False, {"reason": f"policy must be one of {QOS_POLICIES}"})
    with sim.LOCK:
        snap = sim.get_snapshot()
        if not _link(snap, link):
            return _result("apply_qos_policy", False, {"reason": f"unknown link {link}"})
        if _link(snap, link)["qos_policy"] == policy:
            return _result("apply_qos_policy", True, {"link": link, "policy": policy,
                                                      "note": "already applied"}, verified=True)
        saved = sim.export_state()
        sim.set_qos(link, policy)
        loss = _worst_loss([link])
        if loss < LOSS_LIMIT_PCT:
            return _result("apply_qos_policy", True, {"link": link, "policy": policy,
                                                      "post_fix_loss_pct": loss}, verified=True)
        # QoS cannot fix a physical fault: keep it only if it did not make things worse.
        before = _link(snap, link)["packet_loss_pct"]
        if loss >= before:
            sim.import_state(saved)
            return _result("apply_qos_policy", False, {"reason": "QoS did not improve loss",
                                                       "post_fix_loss_pct": loss}, rolled_back=True)
        return _result("apply_qos_policy", False, {"link": link, "policy": policy, "post_fix_loss_pct": loss,
                                                   "reason": "improved but still above 1% loss"})


_CREW = {
    "splice": "Roll a crew with OTDR + splice kit. Locate the break on this span, splice, and re-test "
              "until Rx is back above -12 dBm.",
    "qos": "No truck roll needed. Optics are healthy; this is congestion. Keep the QoS policy on and "
           "review capacity/bulk traffic at the NOC.",
    "power": "Check transceiver Tx power / patch-cord seating on both ends; clean connectors and re-test.",
}


def dispatch_field_alert(tower_span: str, readings: dict, action_needed: str) -> dict:
    if action_needed not in ACTIONS_NEEDED:
        return _result("dispatch_field_alert", False, {"reason": f"action_needed must be one of {ACTIONS_NEEDED}"})
    span = tower_span.upper().replace("_", "-")
    link = next((l for l in sim.LINKS if l[0] == span), None) or \
        next((l for l in sim.LINKS if {l[1], l[2]} == set(span.replace("–", "-").split("-"))), None)
    span_txt = f"{link[1]}–{link[2]} (span {link[0]})" if link else tower_span
    rx = readings.get("rx_dbm")
    loss = readings.get("packet_loss_pct")
    facts = []
    if rx is not None:
        facts.append(f"Rx {rx} dBm (healthy ≈ {sim.HEALTHY_RX})")
    if loss is not None:
        facts.append(f"packet loss {loss}%")
    if readings.get("crc_error_rate") is not None:
        facts.append(f"CRC errors {readings['crc_error_rate']}")
    sev = "critical" if (loss or 0) >= 5 or (rx is not None and rx < -30) else "warning"
    card = {"title": {"splice": "Fiber fault — splice required", "qos": "Congestion — QoS applied",
                      "power": "Optical power issue"}[action_needed],
            "severity": sev, "span": span_txt, "readings": readings,
            "summary": f"{span_txt}: " + "; ".join(facts) + ".",
            "crew_instruction": _CREW[action_needed], "action_needed": action_needed,
            "ts": time.strftime("%H:%M:%S")}
    with _lock:
        same_span = [a for a in ALERTS if a["span"] == span_txt]
        if any(a["action_needed"] == action_needed and a["readings"] == readings for a in same_span):
            return _result("dispatch_field_alert", True, {"note": "duplicate alert suppressed (crew already has it)"},
                           verified=True)
        if len(same_span) >= MAX_ALERTS_PER_SPAN:
            return _result("dispatch_field_alert", False, {"reason": f"alert limit reached for {span_txt}"})
        ALERTS.append(card)
    return _result("dispatch_field_alert", True, {"card": card}, verified=True)


TOOLS = {"get_topology_health": get_topology_health, "reroute_traffic": reroute_traffic,
         "apply_qos_policy": apply_qos_policy, "dispatch_field_alert": dispatch_field_alert}


def call_tool(name: str, args: dict | None = None) -> dict:
    """Single entry point for the LLM. Unknown tools / bad args never raise."""
    fn = TOOLS.get(name)
    if not fn:
        return _result(name, False, {"reason": f"unknown tool {name}"})
    try:
        return fn(**(args or {}))
    except TypeError as e:
        return _result(name, False, {"reason": f"bad arguments: {e}"})
    except Exception as e:  # never let a tool crash the live demo
        return _result(name, False, {"reason": f"internal error: {e}"})
