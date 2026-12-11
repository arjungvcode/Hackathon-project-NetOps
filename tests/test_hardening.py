"""Hardening: things a judge (or a live LLM) might do that the happy-path tests don't cover.

Covers random fault storms with invariants, every overlap of faults, rapid clicks, reset in the
middle of an agent run, hostile or malformed tool calls from the AI, Tier-1 edge cases and the
UI builders never crashing on odd input. No network: FORCE_MOCK_AI is on, Claude is faked.
"""
import os

os.environ["AGENT_STEP_DELAY"] = "0"
os.environ["FORCE_MOCK_AI"] = "true"

import itertools
import random
import threading
import time
import types

import pytest

import agent
import guardrails as gr
import orchestrator as orch
import simulator as sim
import ui_components as ui

STATUSES = {"HEALTHY", "ANOMALY", "RESOLVING", "MITIGATED", "ESCALATED"}
ACTIONS = [("fiber_cut", l) for l in sim.PRIMARIES] + [("bent_fiber", l) for l in sim.PRIMARIES] + \
          [("traffic_surge", None), ("saturated_backup", None)]


def _worst() -> float:
    return max(l["packet_loss_pct"] for l in sim.get_snapshot()["links"])


@pytest.fixture(autouse=True)
def _clean():
    orch.reset()
    yield
    orch.reset()


def _settle(rounds: int = 6) -> dict:
    st = orch.tick(wait=True)
    for _ in range(rounds):
        st = orch.tick(wait=True)
    return st


def _check_invariants(st: dict) -> None:
    assert st["status"] in STATUSES
    snap = st["snapshot"]
    # Only primaries are ever moved, and only onto the backup.
    assert set(sim.export_state()["rerouted"]) <= set(sim.PRIMARIES)
    # A MITIGATED or HEALTHY screen must be telling the truth.
    if st["status"] in ("MITIGATED", "HEALTHY"):
        assert max(l["packet_loss_pct"] for l in snap["links"]) < gr.LOSS_LIMIT_PCT
    # Escalation always leaves the crew something to act on.
    if st["status"] == "ESCALATED":
        assert st["alerts"]
    # Every verified reroute really did leave the path under the loss limit at that moment.
    for h in gr.HISTORY:
        if h["action"] == "reroute_traffic" and h["verified"] and "post_fix_loss_pct" in h["details"]:
            assert h["details"]["post_fix_loss_pct"] < gr.LOSS_LIMIT_PCT
    # One incident line per distinct incident: no double handling.
    # While an agent is still starting up it may not have written its incident line yet, so allow one behind.
    incidents = [e for e in st["log"] if e["step"] == "incident"]
    if st["running"]:
        assert len(orch._handled) - 1 <= len(incidents) <= len(orch._handled)
    else:
        assert len(incidents) == len(orch._handled)
    # The UI builders must render whatever state we reached.
    ui.banner(st["status"], snap["scenario"], agent.ai_mode())
    ui.kpi_strip(snap, st["alerts"]); ui.topology_svg(snap); ui.tower_grid(snap)
    ui.feed(st["log"], st["running"]); ui.alerts_html(st["alerts"])


# ------------------------------------------------------------------ fault storms
@pytest.mark.parametrize("seed", range(40))
def test_random_fault_storm_keeps_every_invariant(seed):
    rng = random.Random(seed)
    for _ in range(rng.randint(1, 6)):
        fault, link = rng.choice(ACTIONS)
        sim.inject_fault(fault, link)
        if rng.random() < 0.5:  # sometimes the judge clicks again before the agent finishes
            _check_invariants(orch.tick())
        else:
            _check_invariants(_settle(2))
    _check_invariants(_settle())


@pytest.mark.parametrize("combo", list(itertools.combinations(ACTIONS, 2)))
def test_every_pair_of_faults_ends_in_an_honest_state(combo):
    for fault, link in combo:
        sim.inject_fault(fault, link)
    st = _settle()
    _check_invariants(st)
    assert st["status"] in ("MITIGATED", "ESCALATED", "HEALTHY")
    # If service is not restored, the screen must say so.
    if _worst() >= gr.LOSS_LIMIT_PCT:
        assert st["status"] == "ESCALATED"


def test_same_storm_gives_same_result_every_time():
    def run():
        orch.reset()
        for fault, link in [("bent_fiber", "L1-2"), ("traffic_surge", None), ("fiber_cut", "L3-4")]:
            sim.inject_fault(fault, link)
            _settle(1)
        return sim.export_state(), _settle()["status"]
    assert run() == run() == run()


# ------------------------------------------------------------------ multi-span realism
def test_second_cut_does_not_silently_repair_the_first():
    sim.inject_fault("fiber_cut", "L1-2")
    sim.inject_fault("fiber_cut", "L2-3")
    down = {l["id"] for l in sim.get_snapshot()["links"] if l["state"] == "down"}
    assert down == {"L1-2", "L2-3"}


def test_two_cuts_are_both_rerouted_or_honestly_escalated():
    sim.inject_fault("fiber_cut", "L1-2")
    sim.inject_fault("fiber_cut", "L2-3")
    st = _settle()
    _check_invariants(st)
    assert st["status"] == "MITIGATED" and _worst() < 1


def test_cut_and_bend_on_the_same_span_counts_as_a_cut():
    sim.inject_fault("bent_fiber", "L2-3"); sim.inject_fault("fiber_cut", "L2-3")
    l23 = next(l for l in sim.get_snapshot()["links"] if l["id"] == "L2-3")
    assert l23["state"] == "down" and l23["rx_dbm"] == sim.CUT_RX


def test_everything_at_once_never_claims_success_it_lacks():
    for fault, link in ACTIONS:
        sim.inject_fault(fault, link)
    st = _settle()
    _check_invariants(st)
    assert st["status"] == "ESCALATED" and st["alerts"]


# ------------------------------------------------------------------ rapid clicks / concurrency
def test_hammering_the_same_button_handles_the_incident_once():
    for _ in range(30):
        sim.inject_fault("fiber_cut", "L2-3")
        orch.tick()
    st = _settle()
    assert len(orch._handled) == 1 and st["status"] == "MITIGATED"
    reroutes = [h for h in gr.HISTORY if h["action"] == "reroute_traffic" and not h["details"].get("note")]
    assert len(reroutes) == 1


def test_many_threads_ticking_and_clicking_at_once_do_not_corrupt_state():
    errors = []

    def clicker(seed):
        rng = random.Random(seed)
        try:
            for _ in range(15):
                fault, link = rng.choice(ACTIONS)
                sim.inject_fault(fault, link)
                orch.tick()
        except Exception as e:  # pragma: no cover - this is what we are checking for
            errors.append(e)

    threads = [threading.Thread(target=clicker, args=(i,)) for i in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)
    assert not errors
    _check_invariants(_settle())


def test_reset_in_the_middle_of_a_slow_agent_run_leaves_a_clean_network(monkeypatch):
    """A slow live model must not keep acting on the network after the presenter presses Reset."""
    release = threading.Event()

    def slow_resolve(snapshot, tier1, log):
        log({"step": "reasoning", "text": "thinking slowly"})
        release.wait(5)
        log({"step": "tool_call", "name": "reroute_traffic", "args": {}})
        gr.call_tool("reroute_traffic", {"from_link": "L2-3", "to_link": "L4-1"})

    monkeypatch.setattr(agent, "tier2_resolve", slow_resolve)
    monkeypatch.setattr(orch, "RESET_JOIN_TIMEOUT_S", 0.2, raising=False)
    sim.inject_fault("fiber_cut", "L2-3")
    orch.tick()
    started = time.monotonic()
    orch.reset()
    assert time.monotonic() - started < 3, "Reset must not freeze the screen while the model thinks"
    release.set()
    time.sleep(0.3)
    st = orch.tick()
    assert sim.export_state()["rerouted"] == [] and st["log"] == [] and st["status"] == "HEALTHY"


# ------------------------------------------------------------------ hostile / malformed AI tool calls
@pytest.mark.parametrize("name,args", [
    ("reroute_traffic", {"from_link": "L4-1", "to_link": "L2-3"}),        # backup -> primary
    ("reroute_traffic", {"from_link": "L2-3", "to_link": "L1-2"}),        # primary -> primary
    ("reroute_traffic", {"from_link": "L2-3", "to_link": "L2-3"}),        # onto itself
    ("reroute_traffic", {"from_link": "'; DROP TABLE links;--", "to_link": "L4-1"}),
    ("reroute_traffic", {"from_link": ["L2-3"], "to_link": "L4-1"}),      # wrong type
    ("reroute_traffic", {"from_link": None, "to_link": None}),
    ("reroute_traffic", {}),
    ("apply_qos_policy", {"link": "L1-2", "policy": "drop_all"}),
    ("apply_qos_policy", {"link": "L9-9", "policy": "rate_limit_bulk"}),
    ("apply_qos_policy", {"link": {"id": "L1-2"}, "policy": "rate_limit_bulk"}),
    ("dispatch_field_alert", {"tower_span": None, "readings": {}, "action_needed": "splice"}),
    ("dispatch_field_alert", {"tower_span": "L2-3", "readings": "not a dict", "action_needed": "splice"}),
    ("dispatch_field_alert", {"tower_span": "L2-3", "readings": {}, "action_needed": "reboot_core"}),
    ("shutdown_router", {"id": "T1"}),
    ("__import__", {"name": "os"}),
    ("get_topology_health", {"unexpected": True}),
])
def test_bad_ai_requests_are_refused_without_touching_the_network(name, args):
    sim.inject_fault("fiber_cut", "L2-3")
    before = sim.export_state()
    res = gr.call_tool(name, args)
    assert {"ok", "action", "details", "verified", "rolled_back"} <= set(res)
    assert res["ok"] is False
    assert sim.export_state() == before


def test_rerouting_a_healthy_span_is_refused_no_pointless_changes():
    res = gr.call_tool("reroute_traffic", {"from_link": "L1-2", "to_link": "L4-1"})
    assert not res["ok"] and sim.export_state()["rerouted"] == []


def test_html_or_script_in_ai_text_is_escaped_on_screen():
    evil = '<img src=x onerror="alert(1)"><script>alert(2)</script>'
    gr.call_tool("dispatch_field_alert", {"tower_span": evil, "readings": {"rx_dbm": evil}, "action_needed": "splice"})
    page = ui.alerts_html(gr.ALERTS) + ui.feed([{"ts": "00:00:00", "step": "reasoning", "text": evil},
                                                 {"ts": "00:00:01", "step": "tool_call", "name": evil, "args": {"x": evil}}],
                                                False)
    assert "<script>" not in page and "<img" not in page


def test_alert_spam_from_a_looping_model_is_capped():
    for _ in range(50):
        gr.call_tool("dispatch_field_alert", {"tower_span": "L2-3", "readings": {"rx_dbm": -40}, "action_needed": "splice"})
    assert len(gr.ALERTS) <= gr.MAX_ALERTS_PER_SPAN * len(sim.LINK_IDS)


class _FakeBlock(types.SimpleNamespace):
    pass


def _fake_claude(responses):
    """Stand-in for anthropic.Anthropic that replays scripted tool calls."""
    script = iter(responses)

    class Client:
        def __init__(self, *a, **k):
            self.messages = self

        def create(self, **kw):
            return next(script)
    return types.SimpleNamespace(Anthropic=Client)


def _resp(*blocks, stop="tool_use"):
    return types.SimpleNamespace(content=list(blocks), stop_reason=stop)


def test_live_model_that_proposes_unsafe_actions_cannot_break_anything(monkeypatch):
    unsafe = _resp(
        _FakeBlock(type="text", text="I'll move the backup onto the cut span."),
        _FakeBlock(type="tool_use", id="1", name="reroute_traffic", input={"from_link": "L4-1", "to_link": "L2-3"}),
        _FakeBlock(type="tool_use", id="2", name="delete_everything", input={}),
        _FakeBlock(type="tool_use", id="3", name="apply_qos_policy", input={"link": "L2-3", "policy": "drop_all"}),
    )
    done = _resp(_FakeBlock(type="text", text="Done."), stop="end_turn")
    monkeypatch.setitem(__import__("sys").modules, "anthropic", _fake_claude([unsafe, done]))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test"); monkeypatch.setenv("FORCE_MOCK_AI", "false")
    sim.inject_fault("fiber_cut", "L2-3")
    logs = []
    agent.tier2_resolve(sim.get_snapshot(), agent.tier1_screen(sim.get_snapshot()), logs.append)
    results = [e["result"] for e in logs if e["step"] == "tool_result"]
    assert results and not any(r["ok"] for r in results)
    assert sim.export_state()["rerouted"] == [] and sim.export_state()["qos"] == {}


def test_live_model_that_errors_falls_back_to_planner_and_still_fixes(monkeypatch):
    class Boom:
        def __init__(self, *a, **k):
            raise TimeoutError("venue wifi")
    monkeypatch.setitem(__import__("sys").modules, "anthropic", types.SimpleNamespace(Anthropic=Boom))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test"); monkeypatch.setenv("FORCE_MOCK_AI", "false")
    sim.inject_fault("fiber_cut", "L2-3")
    logs = []
    agent.tier2_resolve(sim.get_snapshot(), agent.tier1_screen(sim.get_snapshot()), logs.append)
    assert any("deterministic planner" in e.get("text", "") for e in logs)
    assert _worst() < 1


def test_live_model_that_never_stops_calling_tools_is_bounded(monkeypatch):
    looping = [_resp(_FakeBlock(type="tool_use", id=str(i), name="get_topology_health", input={})) for i in range(50)]
    monkeypatch.setitem(__import__("sys").modules, "anthropic", _fake_claude(looping))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test"); monkeypatch.setenv("FORCE_MOCK_AI", "false")
    sim.inject_fault("fiber_cut", "L2-3")
    logs = []
    agent.tier2_resolve(sim.get_snapshot(), agent.tier1_screen(sim.get_snapshot()), logs.append)
    assert sum(e["step"] == "tool_call" for e in logs) < 30
    assert _worst() < 1  # planner finished the job after the step budget


# ------------------------------------------------------------------ Tier-1 and config edge cases
def test_tier1_ignores_a_bad_span_that_is_already_rerouted():
    sim.inject_fault("fiber_cut", "L2-3"); gr.reroute_traffic("L2-3", "L4-1")
    assert not agent.tier1_screen(sim.get_snapshot())["anomaly"]


def test_gemini_garbage_answer_falls_back_to_rules(monkeypatch):
    class Model:
        def __init__(self, *a, **k):
            pass

        def generate_content(self, *a, **k):
            return types.SimpleNamespace(text="sure! here's my answer: not json at all")
    fake = types.SimpleNamespace(configure=lambda **k: None, GenerativeModel=Model)
    google = types.ModuleType("google"); google.generativeai = fake
    monkeypatch.setitem(__import__("sys").modules, "google", google)
    monkeypatch.setitem(__import__("sys").modules, "google.generativeai", fake)
    monkeypatch.setenv("GEMINI_API_KEY", "test"); monkeypatch.setenv("FORCE_MOCK_AI", "false")
    sim.inject_fault("fiber_cut", "L2-3")
    res = agent.tier1_screen(sim.get_snapshot(), use_llm=True)
    assert res["source"] == "rules" and res["suspected_cause"] == "fiber"


@pytest.mark.parametrize("value", ["abc", "-1", ""])
def test_a_typo_in_the_step_delay_setting_does_not_break_the_demo(monkeypatch, value):
    monkeypatch.setenv("AGENT_STEP_DELAY", value)
    sim.inject_fault("fiber_cut", "L2-3")
    st = _settle()
    assert st["status"] == "MITIGATED"
    assert not any("Agent error" in e.get("text", "") for e in st["log"])


def test_unknown_fault_or_span_from_the_ui_is_rejected_cleanly():
    with pytest.raises(ValueError):
        sim.inject_fault("earthquake")
    with pytest.raises(ValueError):
        sim.inject_fault("fiber_cut", "L4-1")  # the backup cannot be targeted by a judge button
    assert sim.scenario_name() == "healthy"


def test_long_demo_session_stays_fast():
    for i in range(40):
        orch.run_judge_scenario(list(sim.JUDGE_SCENARIOS)[i % 4])
        _settle(1)
    t0 = time.monotonic()
    for _ in range(20):
        orch.tick()
    assert time.monotonic() - t0 < 1.0
