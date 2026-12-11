"""Track 1 — optical network simulator (ring of 4 towers, 3 primary spans + 1 backup).

Pure, deterministic and thread-safe. Output matches the PRD.md telemetry contract
(extra per-link keys are additive). Guardrails mutate it only through the
`set_*` / `export_state` / `import_state` helpers so every action can be rolled back.
"""
from __future__ import annotations

import copy
import threading
from datetime import datetime, timezone

TOWERS = ["T1", "T2", "T3", "T4"]
LINKS = [
    ("L1-2", "T1", "T2", "primary"),
    ("L2-3", "T2", "T3", "primary"),
    ("L3-4", "T3", "T4", "primary"),
    ("L4-1", "T4", "T1", "backup"),
]
BACKUP = "L4-1"
PRIMARIES = [l[0] for l in LINKS if l[3] == "primary"]
LINK_IDS = [l[0] for l in LINKS]
FAULTS = ("fiber_cut", "bent_fiber", "traffic_surge", "saturated_backup")

TX_DBM = -3.0
HEALTHY_RX = -8.5
CUT_RX = -40.0
BENT_RX = -19.5
BASE_UTIL = 40.0
SURGE_UTIL = 105.0
BACKUP_IDLE_UTIL = 15.0
BACKUP_SATURATED_UTIL = 92.0
QOS_RELIEF = 25.0

# The four mandatory judge scenarios -> faults to inject: (fault, link|None)
JUDGE_SCENARIOS = {
    "Clean Fiber Snap": [("fiber_cut", "L2-3")],
    "Traffic Surge Only": [("traffic_surge", None)],
    "Degraded/Bent Fiber": [("bent_fiber", "L2-3")],
    "Saturated Backup": [("fiber_cut", "L2-3"), ("saturated_backup", None)],
}

LOCK = threading.RLock()


def _fresh() -> dict:
    return {"faults": {}, "rerouted": [], "qos": {}}


_state = _fresh()


# ---------------------------------------------------------------- mutation API
def reset() -> None:
    with LOCK:
        _state.clear()
        _state.update(_fresh())


def inject_fault(fault: str, link: str | None = None) -> None:
    """Add a fault. Faults stack, so overlapping scenarios are possible.

    Fibre faults are kept per span: cutting a second span never silently repairs the first.
    """
    if fault not in FAULTS:
        raise ValueError(f"unknown fault: {fault!r} (expected one of {FAULTS})")
    with LOCK:
        if fault in ("fiber_cut", "bent_fiber"):
            link = link or "L2-3"
            if link not in PRIMARIES:
                raise ValueError(f"{fault} must target a primary span {PRIMARIES}")
            spans = _state["faults"].setdefault(fault, [])
            if link not in spans:
                spans.append(link)
        else:
            _state["faults"][fault] = True


def set_reroute(link: str, on: bool) -> None:
    with LOCK:
        if on and link not in _state["rerouted"]:
            _state["rerouted"].append(link)
        elif not on and link in _state["rerouted"]:
            _state["rerouted"].remove(link)


def set_qos(link: str, policy: str | None) -> None:
    with LOCK:
        if policy:
            _state["qos"][link] = policy
        else:
            _state["qos"].pop(link, None)


def export_state() -> dict:
    with LOCK:
        return copy.deepcopy(_state)


def import_state(saved: dict) -> None:
    with LOCK:
        _state.clear()
        _state.update(copy.deepcopy(saved))


def scenario_name() -> str:
    with LOCK:
        names = sorted(_state["faults"])
        return "+".join(names) if names else "healthy"


# ------------------------------------------------------------------- telemetry
def _link_metrics(st: dict) -> dict[str, dict]:
    faults = st["faults"]
    surge = bool(faults.get("traffic_surge"))
    offered = SURGE_UTIL if surge else BASE_UTIL
    out: dict[str, dict] = {}
    for lid, a, b, role in LINKS:
        rx, crc, state = HEALTHY_RX, 0.0001, "up"
        if lid in faults.get("fiber_cut", ()):
            rx, crc, state = CUT_RX, 1.0, "down"
        elif lid in faults.get("bent_fiber", ()):
            rx, crc, state = BENT_RX, 0.06, "degraded"
        out[lid] = {"id": lid, "from": a, "to": b, "role": role, "state": state,
                    "rx_dbm": rx, "crc_error_rate": crc,
                    "rerouted": lid in st["rerouted"], "qos_policy": st["qos"].get(lid)}

    moved = sum(offered for lid in st["rerouted"] if lid in PRIMARIES)
    for m in out.values():
        if m["role"] == "primary":
            util = 0.0 if m["rerouted"] else offered
        else:
            base = BACKUP_SATURATED_UTIL if faults.get("saturated_backup") else BACKUP_IDLE_UTIL
            util = base + moved
        eff = max(0.0, util - QOS_RELIEF) if (m["qos_policy"] and util > 0) else util
        congestion = max(0.0, (eff - 95.0) * 2.0)
        if m["rerouted"]:
            loss = 0.0
        elif m["state"] == "down":
            loss = 100.0
        elif m["state"] == "degraded":
            loss = max(congestion, min(100.0, m["crc_error_rate"] * 150.0))
        else:
            loss = congestion
        if m["role"] == "backup" and m["state"] == "down":
            loss = 100.0
        latency = 4.2 + max(0.0, eff - 85.0) * 0.8 + loss * 0.3 + (6.0 if (m["role"] == "backup" and moved) else 0.0)
        m.update(utilization_pct=round(min(util, 150.0), 1), packet_loss_pct=round(min(loss, 100.0), 2),
                 latency_ms=round(latency, 1))
    return out


def get_snapshot() -> dict:
    with LOCK:
        lm = _link_metrics(_state)
        scenario = scenario_name()
    towers = []
    for t in TOWERS:
        adj = [m for m in lm.values() if t in (m["from"], m["to"])]
        rx = min(m["rx_dbm"] for m in adj)
        crc = max(m["crc_error_rate"] for m in adj)
        loss = max(m["packet_loss_pct"] for m in adj)
        load = round(sum(m["utilization_pct"] for m in adj) / len(adj))
        bad_optics = rx < -15 or crc > 0.01
        if loss >= 5:
            status = "critical"
        elif loss >= 1 or load > 90:
            status = "warn"
        elif bad_optics:
            status = "mitigated"
        else:
            status = "ok"
        towers.append({"id": t, "tx_dbm": TX_DBM, "rx_dbm": rx, "crc_error_rate": crc,
                       "packet_loss_pct": loss, "latency_ms": max(m["latency_ms"] for m in adj),
                       "load_pct": load, "status": status})
    links = [{k: m[k] for k in ("id", "from", "to", "role", "state", "utilization_pct", "rx_dbm",
                                "crc_error_rate", "packet_loss_pct", "latency_ms", "rerouted", "qos_policy")}
             for m in lm.values()]
    return {"timestamp": datetime.now(timezone.utc).isoformat(), "scenario": scenario,
            "towers": towers, "links": links}
