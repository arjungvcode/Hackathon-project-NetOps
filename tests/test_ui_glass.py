"""Tests for the glass theme (ui_glass) and the theme switch in main.py."""
import os
import pathlib
import re

os.environ["AGENT_STEP_DELAY"] = "0"
os.environ["FORCE_MOCK_AI"] = "true"

import pytest

import orchestrator as orch
import simulator as sim
import ui_glass as g

APP = str(pathlib.Path(__file__).resolve().parent.parent / "main.py")
MODE = {"forced_mock": True, "tier1": "rules", "tier2": "planner"}


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    monkeypatch.delenv("NETOPS_THEME", raising=False)
    orch.reset()
    yield
    orch.reset()


def _state(scenario: str | None = None) -> dict:
    if scenario:
        orch.run_judge_scenario(scenario)
    orch.tick(wait=True)
    return orch.tick()


# --- theme choice ---------------------------------------------------------------------------------
@pytest.mark.parametrize("env,want", [(None, "glass"), ("glass", "glass"), ("classic", "classic"), (" Classic ", "classic"),
                                      ("neon", "glass"), ("", "glass")])
def test_default_theme_from_env(monkeypatch, env, want):
    if env is not None:
        monkeypatch.setenv("NETOPS_THEME", env)
    assert g.default_theme() == want


# --- motion and accessibility rules in the CSS -------------------------------------------------------
def test_css_has_spring_and_respects_reduced_motion():
    assert g.SPRING in g.CSS and ".stButton button:hover" in g.CSS and ".stButton button:active" in g.CSS
    rm = re.search(r"@media \(prefers-reduced-motion: reduce\)\{([^}]*)\}", g.CSS)
    assert rm and "animation:none!important" in rm.group(1) and "transition:none!important" in rm.group(1)
    assert "%%" not in g.CSS  # the template was fully formatted


def test_css_is_offline_only():
    for bad in ("http://", "https://", "@import", "url(http"):
        assert bad not in g.CSS


def test_focus_outline_for_keyboard_users():
    assert ":focus-visible" in g.CSS


# --- history helper ------------------------------------------------------------------------------
def test_push_history_is_pure_and_capped():
    st = _state()
    hist = []
    for i in range(g.HISTORY_MAX + 15):
        new = g.push_history(hist, st, f"00:00:{i:02d}")
        assert len(new) == len(hist) + 1 or len(new) == g.HISTORY_MAX
        hist = new
    assert len(hist) == g.HISTORY_MAX and hist[-1]["t"] == f"00:00:{g.HISTORY_MAX + 14:02d}"
    before = list(hist)
    g.push_history(hist, st, "x")
    assert hist == before  # input not mutated


def test_history_dips_on_fault_and_recovers():
    sim.inject_fault("fiber_cut", "L2-3")
    raw = orch.tick()
    assert g.delivered_pct(raw["snapshot"]) < 100
    healed = _state()
    assert g.delivered_pct(healed["snapshot"]) == 100


# --- focus card ------------------------------------------------------------------------------------
def test_focus_picks_the_cut_span_then_the_rerouted_one():
    sim.inject_fault("fiber_cut", "L3-4")
    st = orch.tick()
    assert g.focus_link(st["snapshot"], st["tier1"])["id"] == "L3-4"
    st = _state()
    f = g.focus_link(st["snapshot"], st["tier1"])
    assert f["id"] == "L3-4" and f["rerouted"]
    assert "REROUTED" in g.focus_card(f, st["tier1"], st["status"])


def test_focus_empty_when_healthy():
    st = _state()
    assert g.focus_link(st["snapshot"], st["tier1"]) is None
    assert "ALL SPANS HEALTHY" in g.focus_card(None, st["tier1"], st["status"])


def test_topology_rings_the_focus_link_only():
    sim.inject_fault("fiber_cut", "L1-2")
    st = orch.tick()
    svg = g.topology_svg(st["snapshot"], "L1-2", now_s=12.37)
    assert svg.count('class="ring"') == 1
    assert "animation-delay:-0.37s" in svg  # flow keeps its phase across the 1 s refresh


@pytest.mark.parametrize("now,want", [(0, "-0.00s"), (5.25, "-0.25s"), (1e9 + 0.5, "-0.50s")])
def test_flow_delay(now, want):
    assert g.flow_delay(now) == want


# --- status never by colour alone ------------------------------------------------------------------
@pytest.mark.parametrize("status", list(g.BANNER))
def test_statusbar_has_word_and_icon(status):
    out = g.statusbar(status, "x", MODE)
    assert status in out and g.BANNER[status][1] in out and 'role="status"' in out


def test_statusbar_pops_only_on_change():
    assert "pop" in g.statusbar("HEALTHY", "x", MODE, changed=True)
    assert "pop" not in g.statusbar("HEALTHY", "x", MODE, changed=False)


def test_tower_and_kpi_show_words():
    st = _state("Clean Fiber Snap")
    grid = g.tower_grid(st["snapshot"])
    assert any(word in grid for _, _, word in g.STATUS.values())
    kpi = g.kpi_strip(st["snapshot"], st["alerts"])
    assert "Traffic delivered" in kpi and ("✓" in kpi or "✕" in kpi)


# --- chart -----------------------------------------------------------------------------------------
def test_chart_empty_and_single_point():
    assert "empty" in g.history_chart([])
    one = g.history_chart([{"t": "10:00:00", "v": 100.0, "status": "HEALTHY"}])
    assert "<svg" in one and "nan" not in one.lower()


def test_chart_has_a_tooltip_per_point_and_escapes():
    hist = [{"t": f"10:00:{i:02d}", "v": 100.0 - (i % 7) * 4, "status": "RESOLVING"} for i in range(30)]
    hist[3]["t"] = "<b>x</b>"
    out = g.history_chart(hist)
    assert out.count('class="pt"') == 30 and out.count('class="tip"') == 30
    assert "<b>x</b>" not in out and "&lt;b&gt;" in out
    assert "nan" not in out.lower() and "inf" not in out.lower()


def test_chart_handles_total_loss():
    hist = [{"t": "a", "v": 100.0, "status": "HEALTHY"}, {"t": "b", "v": 0.0, "status": "ANOMALY"}]
    out = g.history_chart(hist)
    assert "0%" in out and "nan" not in out.lower()


# --- entrance springs only on new items -----------------------------------------------------------
def test_feed_marks_only_unseen_entries_new():
    st = _state("Clean Fiber Snap")
    n = len(st["log"])
    assert n >= 3
    assert g.feed(st["log"], False, seen=n).count(" new ") == 0
    assert g.feed(st["log"], False, seen=n - 2).count('class="ev new ') == 2
    assert g.feed(st["log"], False, seen=0).count('class="ev new ') == n


def test_alerts_mark_only_unseen_new():
    st = _state("Clean Fiber Snap")
    n = len(st["alerts"])
    assert n >= 1
    assert " new" not in g.alerts_html(st["alerts"], seen=n)
    assert g.alerts_html(st["alerts"], seen=n - 1).count(" new") == 1


def test_feed_escapes_llm_text():
    log = [{"ts": "00:00:00", "step": "reasoning", "text": "<img src=x onerror=alert(1)>"}]
    out = g.feed(log, True)
    assert "<img" not in out and "AI agent working" in out


# --- every state renders in the new look ---------------------------------------------------------
@pytest.mark.parametrize("scenario", list(sim.JUDGE_SCENARIOS) + [None])
def test_glass_renders_every_state(scenario):
    st = _state(scenario)
    snap = st["snapshot"]
    focus = g.focus_link(snap, st["tier1"])
    hist = g.push_history(g.push_history([], st, "a"), st, "b")
    parts = (g.statusbar(st["status"], snap["scenario"], MODE), g.kpi_strip(snap, st["alerts"]),
             g.topology_svg(snap, focus["id"] if focus else None), g.focus_card(focus, st["tier1"], st["status"]),
             g.tower_grid(snap), g.feed(st["log"], st["running"]), g.alerts_html(st["alerts"]), g.history_chart(hist))
    for p in parts:
        assert p and "nan" not in p.lower() and ">None<" not in p
        assert "\n\n" not in p  # a blank line would let Markdown break the HTML


# --- the app itself, in both looks ---------------------------------------------------------------
def _app(theme: str | None, monkeypatch):
    st_testing = pytest.importorskip("streamlit.testing.v1")
    if theme:
        monkeypatch.setenv("NETOPS_THEME", theme)
    return st_testing.AppTest.from_file(APP, default_timeout=30).run()


@pytest.mark.parametrize("theme", ["glass", "classic"])
def test_app_runs_in_both_looks_and_buttons_work(theme, monkeypatch):
    at = _app(theme, monkeypatch)
    assert not at.exception
    html_out = "".join(m.value for m in at.markdown)
    assert ('class="hero"' in html_out) == (theme == "glass")
    assert at.toggle(key="classic_look").value == (theme == "classic")
    for label in ("Snap Fiber", "Bend Cable", "Flood Traffic", "Saturate Backup", "Reset"):
        assert any(label in b.label for b in at.button), label  # keyboard shortcuts find buttons by these words
    next(b for b in at.button if "Snap Fiber" in b.label).click().run()
    assert not at.exception and "fiber_cut" in sim.scenario_name()
    next(b for b in at.button if "Reset" in b.label).click().run()
    assert not at.exception and sim.scenario_name() == "healthy"


def test_classic_toggle_switches_back_and_forth(monkeypatch):
    at = _app(None, monkeypatch)
    assert any('class="hero"' in m.value for m in at.markdown)
    at.toggle(key="classic_look").set_value(True).run()
    assert not at.exception and not any('class="hero"' in m.value for m in at.markdown)
    assert any("📡 Autonomous NetOps" in t.value for t in at.title)
    at.toggle(key="classic_look").set_value(False).run()
    assert not at.exception and any('class="hero"' in m.value for m in at.markdown)


def test_app_glass_keeps_history_across_reruns(monkeypatch):
    at = _app("glass", monkeypatch)
    at.run()
    at.run()
    assert len(at.session_state["hist"]) >= 3 and at.session_state["last_status"] == "HEALTHY"


@pytest.mark.parametrize("scenario", list(sim.JUDGE_SCENARIOS))
def test_app_glass_shows_each_scenario(scenario, monkeypatch):
    at = _app("glass", monkeypatch)
    next(b for b in at.button if b.label == scenario).click().run()
    assert not at.exception
    orch.tick(wait=True)
    at.run()
    assert not at.exception
    page = "".join(m.value for m in at.markdown)
    assert "Focus" in page and "Traffic delivered" in page
