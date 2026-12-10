import pytest

import simulator as sim


@pytest.fixture(autouse=True)
def _clean():
    sim.reset()
    yield
    sim.reset()


def test_snapshot_matches_contract():
    s = sim.get_snapshot()
    assert len(s["towers"]) == 4 and s["scenario"] == "healthy"
    assert {"id", "tx_dbm", "rx_dbm", "crc_error_rate", "packet_loss_pct",
            "latency_ms", "load_pct", "status"} <= set(s["towers"][0])
    assert {"id", "from", "to", "role", "state", "utilization_pct"} <= set(s["links"][0])
    assert all(t["status"] == "ok" and t["packet_loss_pct"] == 0 for t in s["towers"])


def test_fiber_cut_gives_minus_40_dbm_and_total_loss():
    sim.inject_fault("fiber_cut", "L2-3")
    s = sim.get_snapshot()
    link = next(l for l in s["links"] if l["id"] == "L2-3")
    assert link["rx_dbm"] == -40.0 and link["state"] == "down" and link["packet_loss_pct"] == 100
    assert {t["id"]: t["rx_dbm"] for t in s["towers"]}["T2"] == -40.0


def test_surge_causes_queue_drops_with_healthy_optics():
    sim.inject_fault("traffic_surge")
    link = sim.get_snapshot()["links"][0]
    assert link["rx_dbm"] == sim.HEALTHY_RX and link["packet_loss_pct"] > 1


def test_bent_fiber_has_high_crc_and_reduced_rx():
    sim.inject_fault("bent_fiber", "L1-2")
    link = sim.get_snapshot()["links"][0]
    assert link["crc_error_rate"] > 0.01 and -30 < link["rx_dbm"] < -15 and link["state"] == "degraded"


def test_invalid_fault_and_target_rejected():
    with pytest.raises(ValueError):
        sim.inject_fault("meteor")
    with pytest.raises(ValueError):
        sim.inject_fault("fiber_cut", "L4-1")


def test_export_import_roundtrip():
    sim.inject_fault("fiber_cut"); saved = sim.export_state()
    sim.set_reroute("L2-3", True); sim.import_state(saved)
    assert sim.export_state() == saved
