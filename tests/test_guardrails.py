import pytest

import guardrails as gr
import simulator as sim


@pytest.fixture(autouse=True)
def _clean():
    sim.reset(); gr.reset()
    yield
    sim.reset(); gr.reset()


def test_result_shape_everywhere():
    for r in (gr.get_topology_health(), gr.reroute_traffic("L2-3", "L4-1"),
              gr.apply_qos_policy("L2-3", "rate_limit_bulk"),
              gr.dispatch_field_alert("L2-3", {"rx_dbm": -40}, "splice")):
        assert {"ok", "action", "details", "verified", "rolled_back"} <= set(r)


def test_lockout_blocks_when_other_path_down():
    links = [{"id": "P", "role": "primary", "state": "up"}, {"id": "B", "role": "backup", "state": "down"}]
    assert gr.dual_path_lockout(links, "P") is True
    links[1]["state"] = "up"
    assert gr.dual_path_lockout(links, "P") is False


def test_reroute_fixes_clean_cut_and_is_verified():
    sim.inject_fault("fiber_cut", "L2-3")
    r = gr.reroute_traffic("L2-3", "L4-1")
    assert r["ok"] and r["verified"] and not r["rolled_back"]
    assert max(l["packet_loss_pct"] for l in sim.get_snapshot()["links"]) < 1


def test_reroute_is_idempotent_no_flapping():
    sim.inject_fault("fiber_cut", "L2-3")
    gr.reroute_traffic("L2-3", "L4-1"); r = gr.reroute_traffic("L2-3", "L4-1")
    assert r["ok"] and "no-op" in r["details"]["note"]
    assert sim.export_state()["rerouted"] == ["L2-3"]


def test_saturated_backup_rolls_back_and_cooldown_blocks_retry():
    sim.inject_fault("fiber_cut", "L2-3"); sim.inject_fault("saturated_backup")
    before = sim.export_state()
    r = gr.reroute_traffic("L2-3", "L4-1")
    assert not r["ok"] and r["rolled_back"] and sim.export_state() == before
    assert "cooldown" in gr.reroute_traffic("L2-3", "L4-1")["details"]["reason"]


def test_never_reroute_onto_a_dead_backup():
    sim.inject_fault("fiber_cut", "L2-3")
    snap_links = sim.get_snapshot()["links"]
    dead = [dict(l, state="down") if l["role"] == "backup" else l for l in snap_links]
    assert gr.dual_path_lockout(dead, "L2-3")


def test_qos_relieves_surge_and_rejects_bad_policy():
    sim.inject_fault("traffic_surge")
    assert gr.apply_qos_policy("L1-2", "rate_limit_bulk")["verified"]
    assert not gr.apply_qos_policy("L1-2", "nuke")["ok"]


def test_qos_cannot_fix_cut_fiber_and_rolls_back():
    sim.inject_fault("fiber_cut", "L2-3")
    r = gr.apply_qos_policy("L2-3", "prioritize_critical")
    assert not r["ok"] and r["rolled_back"] and sim.export_state()["qos"] == {}


def test_call_tool_never_raises():
    assert not gr.call_tool("rm_rf", {})["ok"]
    assert not gr.call_tool("reroute_traffic", {"bogus": 1})["ok"]


def test_field_alert_card_is_plain_english():
    r = gr.dispatch_field_alert("L2-3", {"rx_dbm": -40.0, "packet_loss_pct": 100}, "splice")
    card = r["details"]["card"]
    assert "T2–T3" in card["span"] and "splice" in card["crew_instruction"].lower() and card["severity"] == "critical"
    assert not gr.dispatch_field_alert("L2-3", {}, "explode")["ok"]
