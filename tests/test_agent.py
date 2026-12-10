import pytest

import agent
import simulator as sim


@pytest.fixture(autouse=True)
def _clean():
    sim.reset()
    yield
    sim.reset()


def test_tier1_healthy_is_quiet():
    assert agent.tier1_screen(sim.get_snapshot())["anomaly"] is False


@pytest.mark.parametrize("fault,cause", [("fiber_cut", "fiber"), ("bent_fiber", "fiber"), ("traffic_surge", "congestion")])
def test_tier1_classifies_cause(fault, cause):
    sim.inject_fault(fault)
    t1 = agent.tier1_screen(sim.get_snapshot())
    assert t1["anomaly"] and t1["suspected_cause"] == cause and t1["affected"]


def test_tool_schemas_cover_all_four_actions():
    assert {t["name"] for t in agent.TOOLS} == {"get_topology_health", "reroute_traffic",
                                                 "apply_qos_policy", "dispatch_field_alert"}
