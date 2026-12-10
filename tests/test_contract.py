"""Contract v1 guard. If this fails you changed a shared JSON shape: update PRD.md + fixtures in the same PR."""
import json
import pathlib

import pytest

import guardrails as gr
import simulator as sim
from scripts.export_fixtures import build

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
TOWER_KEYS = {"id", "tx_dbm", "rx_dbm", "crc_error_rate", "packet_loss_pct", "latency_ms", "load_pct", "status"}
LINK_KEYS = {"id", "from", "to", "role", "state", "utilization_pct", "rx_dbm", "crc_error_rate",
             "packet_loss_pct", "latency_ms", "rerouted", "qos_policy"}
RESULT_KEYS = {"ok", "action", "details", "verified", "rolled_back"}
CARD_KEYS = {"title", "severity", "span", "readings", "summary", "crew_instruction", "action_needed", "ts"}


@pytest.fixture(autouse=True)
def _clean():
    sim.reset(); gr.reset()
    yield
    sim.reset(); gr.reset()


def test_fixtures_are_up_to_date():
    for key, snap in build().items():
        assert json.loads((FIXTURES / f"{key}.json").read_text()) == snap, (
            f"fixtures/{key}.json is stale — run `make fixtures` and commit")


@pytest.mark.parametrize("path", sorted(FIXTURES.glob("*.json")), ids=lambda p: p.stem)
def test_fixture_shapes(path):
    snap = json.loads(path.read_text())
    assert {"timestamp", "scenario", "towers", "links"} == set(snap)
    assert len(snap["towers"]) == 4 and len(snap["links"]) == 4
    assert all(TOWER_KEYS <= set(t) for t in snap["towers"])
    assert all(LINK_KEYS <= set(l) for l in snap["links"])
    assert {l["role"] for l in snap["links"]} == {"primary", "backup"}


def test_every_tool_returns_contract_result_and_card_shape():
    sim.inject_fault("fiber_cut")
    for res in (gr.get_topology_health(), gr.reroute_traffic("L2-3", "L4-1"),
                gr.apply_qos_policy("L1-2", "rate_limit_bulk"),
                gr.dispatch_field_alert("L2-3", {"rx_dbm": -40.0}, "splice")):
        assert RESULT_KEYS == set(res)
    assert CARD_KEYS <= set(gr.ALERTS[-1])
