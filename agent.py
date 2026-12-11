"""Track 2 — Tier-1 fast screen (rules, optionally confirmed by Gemini Flash) and
Tier-2 reasoning loop (Claude tool-use, with a deterministic planner as fallback).

Both tiers degrade gracefully: no API key, missing SDK, timeout or malformed output
=> the rule-based / deterministic path takes over so the live demo never dies.
"""
from __future__ import annotations

import json
import os
import time
from typing import Callable

from dotenv import load_dotenv

import guardrails as gr
import simulator as sim

load_dotenv()

CLAUDE_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

TIER2_SYSTEM_PROMPT = """You are an autonomous NetOps agent for a 4-tower optical ring (primary spans
L1-2, L2-3, L3-4 and backup span L4-1). Telemetry: Rx/Tx dBm, CRC error rate, packet loss, latency, load.

Diagnose first:
- FIBER fault: Rx far below -8.5 dBm (-19 = bent/degraded, -40 = cut) and/or high CRC. Fix by rerouting the
  span to the backup, then dispatch a field alert (splice).
- CONGESTION: optics healthy but load >90% / packet loss. Fix with apply_qos_policy, NOT a reroute.
- If both overlap, apply QoS on the backup BEFORE rerouting so it can absorb the traffic.
Rules: act ONLY through the provided tools; never reroute onto a saturated or down backup (the tool will
roll back and refuse); do not repeat a rolled-back action; verify with get_topology_health; if automation
cannot restore <1% loss, dispatch a field alert instead. Finish with a one-paragraph plain-English summary."""

_LINK = {"type": "string", "enum": sim.LINK_IDS}
TOOLS = [
    {"name": "get_topology_health", "description": "Read current per-link/tower health (read-only).",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "reroute_traffic",
     "description": "Move a primary span's traffic to the backup span. Auto-verified (<1% loss) and rolled back on failure.",
     "input_schema": {"type": "object", "properties": {"from_link": _LINK, "to_link": _LINK},
                      "required": ["from_link", "to_link"]}},
    {"name": "apply_qos_policy", "description": "Apply a QoS policy to relieve congestion on a link.",
     "input_schema": {"type": "object", "properties": {"link": _LINK, "policy": {"type": "string", "enum": list(gr.QOS_POLICIES)}},
                      "required": ["link", "policy"]}},
    {"name": "dispatch_field_alert",
     "description": "Send a plain-English RCA card to the field crew.",
     "input_schema": {"type": "object", "properties": {
         "tower_span": {"type": "string", "description": "Span id, e.g. L2-3"},
         "readings": {"type": "object", "description": "rx_dbm, packet_loss_pct, crc_error_rate"},
         "action_needed": {"type": "string", "enum": list(gr.ACTIONS_NEEDED)}},
         "required": ["tower_span", "readings", "action_needed"]}},
]

Log = Callable[[dict], None]


# ------------------------------------------------------------------ Tier 1
def tier1_screen(snapshot: dict, use_llm: bool = False) -> dict:
    """Fast anomaly screen. Rules are instant; Gemini (if configured) can refine the verdict."""
    findings, affected = [], []
    for l in snapshot["links"]:
        optics_bad = l["rx_dbm"] < -15 or l["crc_error_rate"] > 0.01
        if optics_bad and not l["rerouted"]:
            kind = "cut" if l["rx_dbm"] < -30 else "bent"
            findings.append({"link": l["id"], "kind": kind}); affected.append(l["id"])
        elif not optics_bad and l["packet_loss_pct"] >= gr.LOSS_LIMIT_PCT:  # real packet drops only
            findings.append({"link": l["id"], "kind": "congestion"}); affected.append(l["id"])
    fiber = any(f["kind"] in ("cut", "bent") for f in findings)
    cong = any(f["kind"] == "congestion" for f in findings)
    cause = "fiber" if fiber else "congestion" if cong else "unknown"
    res = {"anomaly": bool(findings), "suspected_cause": cause, "affected": affected,
           "confidence": 0.95 if findings else 0.0, "findings": findings, "source": "rules"}
    if use_llm and res["anomaly"]:
        res = _gemini_refine(snapshot, res)
    return res


def _gemini_refine(snapshot: dict, rules: dict) -> dict:
    key = os.getenv("GEMINI_API_KEY", "")
    if not key or os.getenv("FORCE_MOCK_AI", "false").lower() == "true":
        return rules
    try:
        import google.generativeai as genai  # lazy: optional dependency
        genai.configure(api_key=key)
        model = genai.GenerativeModel(GEMINI_MODEL)
        prompt = ("Optical network telemetry JSON follows. Reply with ONLY JSON "
                  '{"anomaly":bool,"suspected_cause":"fiber|congestion|unknown","confidence":0-1}.\n'
                  + json.dumps({"towers": snapshot["towers"], "links": snapshot["links"]}))
        text = model.generate_content(prompt, request_options={"timeout": 4}).text
        out = json.loads(text[text.index("{"): text.rindex("}") + 1])
        if out.get("suspected_cause") in ("fiber", "congestion", "unknown"):
            return {**rules, "suspected_cause": out["suspected_cause"],
                    "confidence": float(out.get("confidence", rules["confidence"])), "source": "gemini+rules"}
    except Exception:
        pass  # fall back to rules silently — Tier-1 must never block
    return rules


def ai_mode() -> dict:
    """What will actually run right now (for the UI badge). No network calls."""
    forced = os.getenv("FORCE_MOCK_AI", "false").lower() == "true"
    return {"forced_mock": forced,
            "tier1": "gemini+rules" if (os.getenv("GEMINI_API_KEY") and not forced) else "rules",
            "tier2": "claude" if (os.getenv("ANTHROPIC_API_KEY") and not forced) else "deterministic planner"}


# ------------------------------------------------------------------ Tier 2
def _tool(name: str, args: dict, log: Log) -> dict:
    log({"step": "tool_call", "name": name, "args": args})
    res = gr.call_tool(name, args)
    log({"step": "tool_result", "name": name, "result": res})
    return res


def tier2_resolve(snapshot: dict, tier1: dict, log: Log) -> None:
    """Run the agentic loop, streaming every step through `log`."""
    key = os.getenv("ANTHROPIC_API_KEY", "")
    if key and os.getenv("FORCE_MOCK_AI", "false").lower() != "true":
        try:
            _claude_loop(snapshot, tier1, log)
            return
        except Exception as e:
            log({"step": "reasoning", "text": f"Claude unavailable ({type(e).__name__}); switching to the "
                                              "built-in deterministic planner."})
    _planner(snapshot, tier1, log)


def _claude_loop(snapshot: dict, tier1: dict, log: Log) -> None:
    import anthropic  # lazy: optional dependency
    client = anthropic.Anthropic(timeout=20.0, max_retries=1)
    messages = [{"role": "user", "content": "Incident detected by Tier-1.\n" + json.dumps(
        {"tier1": tier1, "telemetry": {"towers": snapshot["towers"], "links": snapshot["links"]}})}]
    for _ in range(8):
        resp = client.messages.create(model=CLAUDE_MODEL, max_tokens=1024, system=TIER2_SYSTEM_PROMPT,
                                      tools=TOOLS, messages=messages)
        messages.append({"role": "assistant", "content": resp.content})
        results = []
        for block in resp.content:
            if block.type == "text" and block.text.strip():
                log({"step": "reasoning", "text": block.text.strip()})
            elif block.type == "tool_use":
                res = _tool(block.name, dict(block.input), log)
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": json.dumps(res)})
        if resp.stop_reason != "tool_use" or not results:
            return
        messages.append({"role": "user", "content": results})
    log({"step": "reasoning", "text": "Step budget reached; handing remaining work to the deterministic planner."})
    _planner(sim.get_snapshot(), tier1, log)


def _pause() -> None:
    try:  # pacing so judges can read the log; a typo in .env must never break the demo
        delay = min(max(float(os.getenv("AGENT_STEP_DELAY", "0.6")), 0.0), 5.0)
    except ValueError:
        delay = 0.6
    if delay:
        time.sleep(delay)


def _planner(snapshot: dict, tier1: dict, log: Log) -> None:
    """Deterministic Tier-2 stand-in with identical tool semantics (offline / demo-proof)."""
    findings = tier1["findings"]
    cuts = [f for f in findings if f["kind"] in ("cut", "bent")]
    cong = [f for f in findings if f["kind"] == "congestion"]
    by_id = {l["id"]: l for l in snapshot["links"]}
    log({"step": "reasoning", "text": "Tier-1 flagged " + ", ".join(f"{f['link']} ({f['kind']})" for f in findings)
         + ". " + ("Optical readings are bad on " + ", ".join(f["link"] for f in cuts) + " — this is physical "
                   "fiber degradation, not congestion. " if cuts else "")
         + ("Optics are healthy but load is saturated on " + ", ".join(f["link"] for f in cong)
            + " — treating as congestion. " if cong else "")})
    _pause(); _tool("get_topology_health", {}, log); _pause()

    backup = sim.BACKUP
    if cuts and any(by_id[f["link"]]["utilization_pct"] > 90 for f in cuts) or \
            (cuts and any(f["kind"] == "congestion" for f in findings)):
        log({"step": "reasoning", "text": "Overlapping fiber fault + traffic surge: relieving the backup with QoS "
                                          "first so it can absorb the rerouted span."})
        _tool("apply_qos_policy", {"link": backup, "policy": "prioritize_critical"}, log); _pause()

    for f in cuts:
        link = f["link"]
        res = _tool("reroute_traffic", {"from_link": link, "to_link": backup}, log); _pause()
        row = by_id[link]  # readings at fault time, before any fix
        readings = {"rx_dbm": row["rx_dbm"], "packet_loss_pct": row["packet_loss_pct"],
                    "crc_error_rate": row["crc_error_rate"]}
        if res["verified"]:
            log({"step": "reasoning", "text": f"Reroute of {link} verified: post-fix loss "
                                              f"{res['details'].get('post_fix_loss_pct', 0)}% (< 1%). Dispatching a crew for the physical repair."})
        else:
            log({"step": "reasoning", "text": f"Reroute of {link} was rolled back/refused ("
                                              f"{res['details'].get('reason')}). Not retrying — escalating to the field crew."})
            _tool("apply_qos_policy", {"link": link, "policy": "prioritize_critical"}, log); _pause()
        _tool("dispatch_field_alert", {"tower_span": link, "readings": readings, "action_needed": "splice"}, log)
        _pause()

    for f in cong:
        link = f["link"]
        res = _tool("apply_qos_policy", {"link": link, "policy": "rate_limit_bulk"}, log); _pause()
        row = by_id[link]
        readings = {"rx_dbm": row["rx_dbm"], "packet_loss_pct": row["packet_loss_pct"]}
        _tool("dispatch_field_alert", {"tower_span": link, "readings": readings, "action_needed": "qos"}, log)
        _pause()

    final = sim.get_snapshot()
    worst = max(l["packet_loss_pct"] for l in final["links"])
    ok = worst < gr.LOSS_LIMIT_PCT
    log({"step": "rca", "ok": ok, "text": (
        f"Network restored: worst-link packet loss is {worst}% (< 1%). Traffic is flowing; physical repair is "
        "queued with the field crew." if ok else
        f"Automation could not fully restore service (worst-link loss {worst}%). Safe actions were rolled back; "
        "field crew has been alerted and must repair the span on site.")})

