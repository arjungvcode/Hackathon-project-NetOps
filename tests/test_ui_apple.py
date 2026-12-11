"""Tests for the Apple look (ui_apple) and the Look menu in main.py."""
import os
import pathlib
import re

os.environ["AGENT_STEP_DELAY"] = "0"
os.environ["FORCE_MOCK_AI"] = "true"

import pytest

import orchestrator as orch
import simulator as sim
import ui_apple as a

APP = str(pathlib.Path(__file__).resolve().parent.parent / "main.py")
MODE = {"forced_mock": True, "tier1": "rules", "tier2": "planner"}


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    monkeypatch.delenv("NETOPS_THEME", raising=False)
    orch.reset()
    yield
    orch.reset()


def _settle(scenario: str | None = None) -> dict:
    if scenario:
        orch.run_judge_scenario(scenario)
    orch.tick(wait=True)
    return orch.tick()


def _hist(states: list[dict]) -> list[dict]:
    h: list[dict] = []
    for i, s in enumerate(states):
        h = a.push_history(h, s, f"00:00:{i:02d}")
    return h


def _luminance(hex_color: str) -> float:
    rgb = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast(fg: str, bg: str) -> float:
    hi, lo = sorted((_luminance(fg), _luminance(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


# --- theme choice ---------------------------------------------------------------------------------
@pytest.mark.parametrize("env,want", [(None, "apple"), ("apple", "apple"), ("glass", "glass"), ("classic", "classic"),
                                      (" Classic ", "classic"), ("neon", "apple"), ("", "apple")])
def test_theme_from_env(monkeypatch, env, want):
    if env is not None:
        monkeypatch.setenv("NETOPS_THEME", env)
    assert a.theme_from_env() == want


# --- CSS rules: offline, motion, contrast ------------------------------------------------------------
def test_css_fully_templated_and_offline():
    assert "%(" not in a.CSS
    for bad in ("http://", "https://", "@import", "url("):
        assert bad not in a.CSS


def test_css_respects_reduced_motion_and_keyboard_focus():
    rm = re.search(r"@media \(prefers-reduced-motion: reduce\)\{([^}]*)\}", a.CSS)
    assert rm and "animation:none!important" in rm.group(1) and "transition:none!important" in rm.group(1)
    assert ":focus-visible" in a.CSS
    assert "cubic-bezier(.16,1,.3,1)" in a.CSS  # entrances use an ease-out curve, not a bounce


def test_css_avoids_decorative_tropes():
    assert "backdrop-filter" not in a.CSS  # no frosted glass for decoration
    assert "background-clip:text" not in a.CSS  # no gradient text
    assert "border-left:4px" not in a.CSS and "border-left:3px" not in a.CSS  # no side stripes on cards


@pytest.mark.parametrize("fg,bg,minimum", [
    (a.LABEL, a.PANEL, 4.5), (a.SECOND, a.PANEL, 4.5), (a.SECOND, a.RAISED, 4.5), (a.LABEL, a.BG, 4.5),
    (a.GREEN, a.PANEL, 4.5), (a.RED, a.PANEL, 4.5), (a.ORANGE, a.PANEL, 4.5), (a.BLUE, a.PANEL, 4.5), (a.TEAL, a.PANEL, 4.5),
    (a.THIRD, a.PANEL, 4.5),  # timestamps and chart axis labels are small, so they get the body-text bar too
])
def test_text_colours_meet_wcag_contrast(fg, bg, minimum):
    assert _contrast(fg, bg) >= minimum, f"{fg} on {bg} = {_contrast(fg, bg):.2f}"


# --- pure helpers ---------------------------------------------------------------------------------
def test_push_history_is_pure_and_capped():
    st = _settle()
    hist: list[dict] = []
    for i in range(a.HISTORY_MAX + 10):
        hist = a.push_history(hist, st, str(i))
    assert len(hist) == a.HISTORY_MAX and hist[-1]["t"] == str(a.HISTORY_MAX + 9)
    before = list(hist)
    a.push_history(hist, st, "x")
    assert hist == before


def test_incident_window_marks_onset_and_restore():
    healthy = _settle()
    sim.inject_fault("fiber_cut", "L2-3")
    broken = orch.tick()
    fixed = _settle()
    hist = _hist([healthy, healthy, broken, broken, fixed, fixed])
    assert a.incident_window(hist) == (2, 4)
    assert a.incident_window(_hist([healthy, broken])) == (1, None)
    assert a.incident_window(_hist([healthy, healthy])) == (None, None)


def test_traffic_panel_says_how_fast_it_recovered():
    healthy = _settle()
    sim.inject_fault("fiber_cut", "L2-3")
    broken = orch.tick()
    fixed = _settle()
    out = a.traffic_panel(_hist([healthy, broken, broken, broken, fixed]))
    assert "Restored in 3 s after the fault" in out and ">Fault<" in out and ">Restored<" in out
    open_incident = a.traffic_panel(_hist([healthy, broken, broken]))
    assert "Fault 1 s ago, fixing" in open_incident and ">Restored<" not in open_incident
    assert "Starting" in a.traffic_panel([])


def test_flow_keeps_phase_across_refresh():
    assert a.flow_delay(12.5) == f"-{12.5 % a.FLOW_PERIOD_S:.2f}s"
    svg = a.ring_svg(_settle()["snapshot"], None, now_s=7.3)
    assert 'class="pulse"' in svg and "animation-delay:-" in svg


def test_cut_span_goes_dark_and_backup_lights_up():
    sim.inject_fault("fiber_cut", "L2-3")
    svg = a.ring_svg(orch.tick()["snapshot"], "L2-3")
    assert ">Cut<" in svg and f'stroke="{a.RED}" stroke-width="1.5"' in svg
    st = _settle()
    svg = a.ring_svg(st["snapshot"], "L2-3")
    assert "Carrying traffic" in svg  # traffic now runs over the backup span


def test_focus_and_inspector():
    st = _settle()
    assert a.focus_link(st["snapshot"], st["tier1"]) is None
    assert "No open incidents" in a.inspector(None, st["tier1"], st["status"])
    sim.inject_fault("fiber_cut", "L3-4")
    st = _settle()
    f = a.focus_link(st["snapshot"], st["tier1"])
    assert f["id"] == "L3-4"
    out = a.inspector(f, st["tier1"], st["status"])
    assert "Span L3-4" in out and "Traffic moved to the backup span" in out


@pytest.mark.parametrize("status", list(a.STATUS))
def test_every_status_has_a_word_and_an_icon(status):
    out = a.status_capsule(status)
    word = a.STATUS[status][0]
    assert word in out and "<svg" in out and 'role="status"' not in out
    assert 'role="status"' in a.status_capsule(status, changed=True)


def test_only_new_feed_rows_animate():
    st = _settle("Clean Fiber Snap")
    n = len(st["log"])
    assert a.activity(st["log"], False, n).count('class="new"') == 0
    assert a.activity(st["log"], False, n - 2).count('class="new"') == 2
    assert "Each step the agent takes" in a.activity([], False)


def test_model_text_is_escaped():
    evil = [{"ts": "00:00:00", "step": "reasoning", "text": "<script>alert(1)</script>"},
            {"ts": "<b>", "step": "tool_call", "name": "<img>", "args": {"x": "<i>"}}]
    out = a.activity(evil, True)
    assert "<script>" not in out and "<img>" not in out and "&lt;script&gt;" in out
    alerts = [{"title": "<b>x</b>", "severity": "critical", "span": "<s>", "crew_instruction": "<u>go</u>", "action_needed": "splice"}]
    assert "<b>x</b>" not in a.crew_panel(alerts) and "&lt;u&gt;go" in a.crew_panel(alerts)


@pytest.mark.parametrize("scenario", [None, *sim.JUDGE_SCENARIOS])
def test_every_scenario_renders_without_gaps(scenario):
    st = _settle(scenario)
    f = a.focus_link(st["snapshot"], st["tier1"])
    hist = _hist([st] * 5)
    parts = (a.toolbar(MODE), a.network_panel(st["snapshot"], st["alerts"], st["status"], f["id"] if f else None, 3.2, True),
             a.traffic_panel(hist), a.inspector(f, st["tier1"], st["status"]), a.activity(st["log"], st["running"]),
             a.towers_table(st["snapshot"]), a.crew_panel(st["alerts"]))
    for p in parts:
        assert p and "\n" not in p  # a blank or indented line would let Markdown break the HTML
        assert "nan" not in p.lower() and "None" not in p


# --- the app ----------------------------------------------------------------------------------------
def _app(theme: str | None, monkeypatch):
    st_testing = pytest.importorskip("streamlit.testing.v1")
    if theme:
        monkeypatch.setenv("NETOPS_THEME", theme)
    return st_testing.AppTest.from_file(APP, default_timeout=30).run()


def test_app_defaults_to_apple_and_buttons_work(monkeypatch):
    at = _app(None, monkeypatch)
    assert not at.exception
    out = "".join(m.value for m in at.markdown)
    assert 'class="toolbar"' in out and 'class="hero"' not in out
    assert at.selectbox(key="look").value == "apple"
    for label in ("Snap Fiber", "Bend Cable", "Flood Traffic", "Saturate Backup", "Reset"):
        assert any(label in b.label for b in at.button), label  # keyboard shortcuts find buttons by these words
    next(b for b in at.button if "Snap Fiber" in b.label).click().run()
    assert not at.exception and "fiber_cut" in sim.scenario_name()
    at.run()
    assert len(at.session_state["hist"]) >= 2
    next(b for b in at.button if "Reset" in b.label).click().run()
    assert not at.exception and sim.scenario_name() == "healthy"


@pytest.mark.parametrize("other,marker", [("glass", 'class="hero"'), ("classic", None)])
def test_look_menu_rolls_back_and_forward(monkeypatch, other, marker):
    at = _app(None, monkeypatch)
    at.selectbox(key="look").set_value(other).run()
    assert not at.exception
    out = "".join(m.value for m in at.markdown)
    assert 'class="toolbar"' not in out
    if marker:
        assert marker in out
    else:
        assert any("📡 Autonomous NetOps" in t.value for t in at.title)
    at.selectbox(key="look").set_value("apple").run()
    assert not at.exception and any('class="toolbar"' in m.value for m in at.markdown)


def test_judge_scenario_from_sidebar(monkeypatch):
    at = _app(None, monkeypatch)
    next(b for b in at.sidebar.button if b.label == "Clean Fiber Snap").click().run()
    assert not at.exception and "fiber_cut" in sim.scenario_name()
