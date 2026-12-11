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
_gen = 0  # bumped on every reset; an agent run from an older generation may no longer act or log
RESET_JOIN_TIMEOUT_S = 2.0  # how long Reset waits for a running agent before cutting it off


class _Cancelled(BaseException):
    """Raised inside a stale agent run so it stops before its next step (not caught by `except Exception`)."""


def _append(entry: dict) -> None:
    with _lock:
        _log.append({"ts": time.strftime("%H:%M:%S"), **entry})


def reset() -> None:
    global _gen, _worker
    with _lock:
        _gen += 1  # any agent still running is now stale: its next log/tool step raises _Cancelled
        worker, _worker = _worker, None
    if worker is not None:
        worker.join(timeout=RESET_JOIN_TIMEOUT_S)
    with _lock:
        _log.clear(); _handled.clear()
    sim.reset(); gr.reset()


def inject(fault: str, link: str | None = None) -> None:
    sim.inject_fault(fault, link)


def run_judge_scenario(name: str) -> None:
    reset()
    for fault, link in sim.JUDGE_SCENARIOS[name]:
        sim.inject_fault(fault, link)


def _run(snapshot: dict, t1: dict, gen: int) -> None:
    def log(entry: dict) -> None:
        with _lock:
            if gen != _gen:
                raise _Cancelled
            _append(entry)

    try:
        t1 = agent.tier1_screen(snapshot, use_llm=True)
        log({"step": "incident", "text": f"Incident: {t1['suspected_cause']} on {', '.join(t1['affected'])} "
                                         f"(confidence {t1['confidence']:.0%}, {t1['source']})"})
        try:
            agent.tier2_resolve(snapshot, t1, log)
        except Exception as e:  # last-resort guard: never crash the demo
            log({"step": "reasoning", "text": f"Agent error ({type(e).__name__}: {e}). Escalating to field crew."})
            for f in t1["findings"]:
                if f["kind"] != "congestion":
                    gr.call_tool("dispatch_field_alert", {"tower_span": f["link"], "readings": {}, "action_needed": "splice"})
    except _Cancelled:
        return  # the presenter pressed Reset; this run must not touch the fresh network


def tick(wait: bool = False) -> dict:
    """Advance one polling cycle and return the full UI state."""
    global _worker
    snap = sim.get_snapshot()
    t1 = agent.tier1_screen(snap)
    sig = (t1["suspected_cause"], tuple(sorted(t1["affected"])))
    with _lock:  # check-and-start is atomic, so two fast clicks can never launch two agents
        running = _worker is not None and _worker.is_alive()
        if t1["anomaly"] and sig not in _handled and not running:
            _handled.add(sig)  # the optional Gemini refine runs inside the worker, never under this lock
            _worker = threading.Thread(target=_run, args=(snap, t1, _gen), daemon=True)
            _worker.start()
        worker = _worker
    if wait and worker is not None:
        worker.join(timeout=60)
    running = worker is not None and worker.is_alive()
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
