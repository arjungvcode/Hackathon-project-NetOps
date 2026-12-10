"""End-to-end: the 4 mandatory judge scenarios, 5x each, plus overlap/flapping stress."""
import os

os.environ["AGENT_STEP_DELAY"] = "0"
os.environ["FORCE_MOCK_AI"] = "true"

import pytest

import guardrails as gr
import orchestrator as orch
import simulator as sim


def _worst():
    return max(l["packet_loss_pct"] for l in sim.get_snapshot()["links"])


@pytest.fixture(autouse=True)
def _clean():
    orch.reset()
    yield
    orch.reset()


@pytest.mark.parametrize("run", range(5))
@pytest.mark.parametrize("name,expected,restored", [
    ("Clean Fiber Snap", "MITIGATED", True),
    ("Traffic Surge Only", "MITIGATED", True),
    ("Degraded/Bent Fiber", "MITIGATED", True),
    ("Saturated Backup", "ESCALATED", False),   # automation must NOT pretend it fixed this
])
def test_judge_scenarios(name, expected, restored, run):
    orch.run_judge_scenario(name)
    st = orch.tick(wait=True); st = orch.tick()
    assert st["status"] == expected
    assert (_worst() < 1) is restored
    assert st["alerts"], "a field alert/RCA card must always be produced"
    assert any(e["step"] == "rca" for e in st["log"])


def test_saturated_backup_is_rolled_back_not_left_half_applied():
    orch.run_judge_scenario("Saturated Backup"); orch.tick(wait=True)
    assert sim.export_state()["rerouted"] == []


def test_overlapping_fiber_cut_and_surge_recovers():
    orch.reset(); sim.inject_fault("fiber_cut", "L2-3"); sim.inject_fault("traffic_surge")
    orch.tick(wait=True); st = orch.tick()
    assert _worst() < 1 and st["status"] == "MITIGATED"


def test_no_route_flapping_over_many_ticks():
    orch.run_judge_scenario("Clean Fiber Snap")
    for _ in range(25):
        orch.tick(wait=True)
    reroutes = [h for h in gr.HISTORY if h["action"] == "reroute_traffic" and not h["details"].get("note")]
    assert len(reroutes) == 1


def test_second_fault_after_first_is_handled_separately():
    orch.run_judge_scenario("Clean Fiber Snap"); orch.tick(wait=True)
    sim.inject_fault("traffic_surge"); orch.tick(wait=True); orch.tick()
    assert _worst() < 1
