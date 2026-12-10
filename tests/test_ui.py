"""UI smoke + component tests. Skipped automatically if streamlit isn't installed."""
import os
import pathlib

os.environ["AGENT_STEP_DELAY"] = "0"
os.environ["FORCE_MOCK_AI"] = "true"

import pytest

import orchestrator as orch
import simulator as sim
import ui_components as ui

st_testing = pytest.importorskip("streamlit.testing.v1")


@pytest.fixture(autouse=True)
def _clean():
    orch.reset()
    yield
    orch.reset()


def test_gauges_color_by_severity():
    assert "#22c55e" in ui.rx_gauge(-8.5) and "#f59e0b" in ui.rx_gauge(-19.5) and "#ef4444" in ui.rx_gauge(-40.0)
    assert "#22c55e" in ui.crc_gauge(0.0001) and "#ef4444" in ui.crc_gauge(1.0)


def test_llm_text_is_escaped():
    log = [{"ts": "00:00:00", "step": "reasoning", "text": "<script>alert(1)</script>"}]
    assert "<script>" not in ui.feed(log, False) and "&lt;script&gt;" in ui.feed(log, False)


@pytest.mark.parametrize("scenario", list(sim.JUDGE_SCENARIOS) + ["healthy"])
def test_render_every_state_without_error(scenario):
    orch.reset()
    if scenario != "healthy":
        orch.run_judge_scenario(scenario)
    st = orch.tick(wait=True); st = orch.tick()
    for html_ in (ui.topology_svg(st["snapshot"]), ui.tower_grid(st["snapshot"]), ui.feed(st["log"], False),
                  ui.alerts_html(st["alerts"]), ui.kpi_strip(st["snapshot"], st["alerts"])):
        assert html_ and "nan" not in html_.lower()
    assert ui.banner(st["status"], st["snapshot"]["scenario"], {"forced_mock": True, "tier1": "rules", "tier2": "x"})


def test_app_runs_and_fault_button_works():
    at = st_testing.AppTest.from_file(str(pathlib.Path(__file__).resolve().parent.parent / "main.py"), default_timeout=30).run()
    assert not at.exception
    next(b for b in at.button if "Snap Fiber" in b.label).click().run()
    assert not at.exception and "fiber_cut" in sim.scenario_name()
    next(b for b in at.button if "Reset" in b.label).click().run()
    assert not at.exception and sim.scenario_name() == "healthy"
