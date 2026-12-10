"""Glue loop: poll simulator -> Tier-1 -> (new incident?) -> Tier-2 in a background thread.

Process-global singleton so the Streamlit UI, tests and scripts share one view.
Each distinct incident signature is handled exactly once => zero route flapping.
"""
from __future__ import annotations

import threading
import time

import agent
import guardrails as gr
import simulator as sim

_lock = threading.RLock()
_log: list[dict] = []
_handled: set[tuple] = set()
_worker: threading.Thread | None = None


def _append(entry: dict) -> None:
    with _lock:
        _log.append({"ts": time.strftime("%H:%M:%S"), **entry})


def reset() -> None:
    if _worker is not None:
        _worker.join(timeout=10)
    with _lock:
        _log.clear(); _handled.clear()
    sim.reset(); gr.reset()


def inject(fault: str, link: str | None = None) -> None:
    sim.inject_fault(fault, link)


def run_judge_scenario(name: str) -> None:
    reset()
    for fault, link in sim.JUDGE_SCENARIOS[name]:
        sim.inject_fault(fault, link)


def _run(snapshot: dict, t1: dict) -> None:
    _append({"step": "incident", "text": f"Incident: {t1['suspected_cause']} on {', '.join(t1['affected'])} "
                                         f"(confidence {t1['confidence']:.0%}, {t1['source']})"})
    try:
        agent.tier2_resolve(snapshot, t1, _append)
    except Exception as e:  # last-resort guard: never crash the demo
        _append({"step": "reasoning", "text": f"Agent error ({type(e).__name__}: {e}). Escalating to field crew."})
        for f in t1["findings"]:
            if f["kind"] != "congestion":
                gr.call_tool("dispatch_field_alert", {"tower_span": f["link"], "readings": {}, "action_needed": "splice"})


def tick(wait: bool = False) -> dict:
    """Advance one polling cycle and return the full UI state."""
    global _worker
    snap = sim.get_snapshot()
    t1 = agent.tier1_screen(snap)
    sig = (t1["suspected_cause"], tuple(sorted(t1["affected"])))
    running = _worker is not None and _worker.is_alive()
    if t1["anomaly"] and sig not in _handled and not running:
        _handled.add(sig)
        t1 = agent.tier1_screen(snap, use_llm=True)
        _worker = threading.Thread(target=_run, args=(snap, t1), daemon=True)
        _worker.start()
    if wait and _worker is not None:
        _worker.join(timeout=60)
    running = _worker is not None and _worker.is_alive()
    snap = sim.get_snapshot()
    t1 = agent.tier1_screen(snap)
    if running:
        status = "RESOLVING"
    elif not t1["anomaly"] and not _log:
        status = "HEALTHY"
    elif not t1["anomaly"]:
        status = "MITIGATED" if any(l["rerouted"] or l["qos_policy"] for l in snap["links"]) else "HEALTHY"
    else:
        status = "ESCALATED" if sig in _handled else "ANOMALY"
    with _lock:
        return {"snapshot": snap, "tier1": t1, "status": status, "log": list(_log),
                "alerts": list(gr.ALERTS), "running": running}
