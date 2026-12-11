"""Track 4 — NOC-grade live dashboard.  Run: streamlit run main.py   (offline-safe: make demo)"""
import os
import time

import streamlit as st
import streamlit.components.v1 as components

import agent
import orchestrator as orch
import simulator as sim
import ui_apple as a
import ui_components as ui
import ui_glass as g

st.set_page_config(page_title="Hybrid-AI NetOps", page_icon="📡", layout="wide")

FAULT_LABEL = {"fiber_cut": "Fiber snapped", "bent_fiber": "Cable bent", "traffic_surge": "Traffic flood",
               "saturated_backup": "Backup saturated"}


def _ic(emoji: str, material: str) -> str:
    """Toast icon: the original emoji in the Classic look, a drawn Material icon otherwise."""
    return emoji if st.session_state.get("look") == "classic" else material


def inject(fault: str, link: str | None) -> None:
    try:
        sim.inject_fault(fault, link)
        st.toast(f"{FAULT_LABEL[fault]}{' on ' + link if link else ''}", icon=_ic("⚡", ":material/bolt:"))
    except ValueError as e:
        st.toast(str(e), icon=_ic("⚠️", ":material/warning:"))


def reset_all() -> None:
    orch.reset()
    st.toast("Network reset to healthy", icon=_ic("♻️", ":material/restart_alt:"))


def judge(name: str) -> None:
    orch.run_judge_scenario(name)
    st.toast(f"Scenario: {name}", icon=_ic("🎯", ":material/play_circle:"))


# --- sidebar -----------------------------------------------------------------------------------
# The look is read first so the whole page is drawn in one style. Apple is the default; Glass (the first redesign) and
# Classic (the pre-redesign UI) stay selectable as rollbacks. NETOPS_THEME=apple|glass|classic sets the default.
if "look" not in st.session_state:
    st.session_state["look"] = a.theme_from_env()
LOOK = st.session_state["look"]
APPLE, GLASS = LOOK == "apple", LOOK == "glass"
st.markdown(a.CSS if APPLE else g.CSS if GLASS else ui.CSS, unsafe_allow_html=True)
components.html(ui.SHORTCUT_JS, height=0)

if APPLE:
    st.sidebar.markdown('<div class="app-id"><i>' + a.icon("bolt", "#fff", 16) + '</i>NetOps</div>', unsafe_allow_html=True)
elif GLASS:
    st.sidebar.markdown('<div class="brand"><i></i>NetOps</div><div class="side-h">Controls</div>', unsafe_allow_html=True)
else:
    st.sidebar.header("Controls")
demo = st.sidebar.toggle("Offline demo mode (no external AI)", value=os.getenv("FORCE_MOCK_AI", "false").lower() == "true",
                         help="Use the deterministic planner + rules. Identical UI, immune to Wi-Fi/API problems.")
os.environ["FORCE_MOCK_AI"] = "true" if demo else "false"
span = st.sidebar.selectbox("Target span for fiber faults", sim.PRIMARIES, index=1)
if APPLE:
    st.sidebar.markdown('<div class="src-h">Judge scenarios</div>', unsafe_allow_html=True)
elif GLASS:
    st.sidebar.markdown('<div class="side-h">Judge scenarios</div>', unsafe_allow_html=True)
else:
    st.sidebar.markdown("**Judge scenarios**")
for name in sim.JUDGE_SCENARIOS:
    st.sidebar.button(name, key=f"j-{name}", on_click=judge, args=(name,), use_container_width=True,
                      icon=None if LOOK == "classic" else ":material/play_circle:")
st.sidebar.caption("Shortcuts: **1** snap · **2** bend · **3** flood · **4** saturate backup · **R** reset")
if APPLE:
    st.sidebar.markdown('<div class="src-h">Appearance</div>', unsafe_allow_html=True)
elif GLASS:
    st.sidebar.markdown('<div class="side-h">Appearance</div>', unsafe_allow_html=True)
st.sidebar.selectbox("Look", list(a.LOOKS), key="look", format_func=a.LOOKS.get,
                     help="Glass and Classic are the earlier looks, kept as backups. NETOPS_THEME sets the default.")

FAULTS = [("Snap Fiber", "✂️", ":material/content_cut:", "fiber_cut", span), ("Bend Cable", "🌀", ":material/gesture:", "bent_fiber", span),
          ("Flood Traffic", "🌊", ":material/waves:", "traffic_surge", None),
          ("Saturate Backup", "🔋", ":material/battery_alert:", "saturated_backup", None)]


def fault_buttons() -> None:
    c = st.columns(5)
    for col, (label, emoji, icon, fault, target) in zip(c, FAULTS, strict=False):
        if LOOK != "classic":
            col.button(label, icon=icon, on_click=inject, args=(fault, target), use_container_width=True)
        else:
            col.button(f"{emoji} {label}", on_click=inject, args=(fault, target), use_container_width=True)
    c[4].button("♻️ Reset" if LOOK == "classic" else "Reset", icon=None if LOOK == "classic" else ":material/restart_alt:",
                on_click=reset_all, type="secondary" if APPLE else "primary", use_container_width=True)


def live_classic(state: dict) -> None:
    snap = state["snapshot"]
    st.markdown(ui.banner(state["status"], snap["scenario"], agent.ai_mode()) + ui.kpi_strip(snap, state["alerts"]),
                unsafe_allow_html=True)
    left, right = st.columns([3, 2])
    with left:
        st.markdown(f'<div class="panel">{ui.topology_svg(snap)}</div>' + ui.tower_grid(snap), unsafe_allow_html=True)
        st.subheader("Field alerts / RCA dispatch")
        st.markdown(ui.alerts_html(state["alerts"]), unsafe_allow_html=True)
    with right:
        st.subheader("AI reasoning & guarded tool calls")
        st.markdown(ui.feed(state["log"], state["running"]), unsafe_allow_html=True)


def _seen(key: str, n: int) -> int:
    """How many items were already on screen, so only new ones animate in. A reset (shorter list) starts over."""
    ss = st.session_state
    seen = ss.get(key, 0) if n >= ss.get(key, 0) else 0
    ss[key] = n
    return seen


def live_apple(state: dict) -> None:
    ss, snap = st.session_state, state["snapshot"]
    now = time.time()
    ss["hist"] = a.push_history(ss.get("hist", []), state, time.strftime("%H:%M:%S", time.localtime(now)))
    changed = ss.get("last_status") != state["status"]
    ss["last_status"] = state["status"]
    feed_seen, alerts_seen = _seen("feed_seen", len(state["log"])), _seen("alerts_seen", len(state["alerts"]))
    focus = a.focus_link(snap, state["tier1"])
    left, right = st.columns([17, 10], gap="medium")
    with left:
        st.markdown(a.network_panel(snap, state["alerts"], state["status"], focus["id"] if focus else None, now, changed)
                    + a.traffic_panel(ss["hist"]), unsafe_allow_html=True)
    with right:
        st.markdown(a.inspector(focus, state["tier1"], state["status"]) + a.activity(state["log"], state["running"], feed_seen),
                    unsafe_allow_html=True)
    st.markdown(a.towers_table(snap) + a.crew_panel(state["alerts"], alerts_seen), unsafe_allow_html=True)


def live_glass(state: dict) -> None:
    ss, snap = st.session_state, state["snapshot"]
    now = time.time()
    ss["hist"] = g.push_history(ss.get("hist", []), state, time.strftime("%H:%M:%S", time.localtime(now)))
    changed = ss.get("last_status") != state["status"]
    ss["last_status"] = state["status"]
    # items already on screen don't replay their entrance spring; a reset (shorter log) starts the count again
    feed_seen = ss.get("feed_seen", 0) if len(state["log"]) >= ss.get("feed_seen", 0) else 0
    alerts_seen = ss.get("alerts_seen", 0) if len(state["alerts"]) >= ss.get("alerts_seen", 0) else 0
    ss["feed_seen"], ss["alerts_seen"] = len(state["log"]), len(state["alerts"])
    focus = g.focus_link(snap, state["tier1"])
    left, right = st.columns([3, 2])
    with left:
        st.markdown(g.card("Live topology", g.topology_svg(snap, focus["id"] if focus else None, now),
                           "pink ring marks the link to watch")
                    + g.kpi_strip(snap, state["alerts"])
                    + g.card("Traffic delivered", g.history_chart(ss["hist"]), "last 90 s · hover for detail"),
                    unsafe_allow_html=True)
    with right:
        st.markdown(g.statusbar(state["status"], snap["scenario"], agent.ai_mode(), changed)
                    + g.focus_card(focus, state["tier1"], state["status"])
                    + g.card("AI reasoning & guarded tool calls", g.feed(state["log"], state["running"], feed_seen)),
                    unsafe_allow_html=True)
    st.markdown(g.card("Towers", g.tower_grid(snap))
                + g.card("Field alerts / RCA dispatch", g.alerts_html(state["alerts"], alerts_seen)), unsafe_allow_html=True)


if APPLE:
    st.markdown(a.toolbar(agent.ai_mode()), unsafe_allow_html=True)
elif GLASS:
    st.markdown('<div class="hero"><div><h1>Autonomous NetOps &amp; Optical Self-Healing</h1>'
                '<p>4-tower fiber ring · Tier-1 rules spot it, a guarded AI agent fixes it</p></div></div>', unsafe_allow_html=True)
else:
    st.title("📡 Autonomous NetOps & Optical Self-Healing")
fault_buttons()


@st.fragment(run_every=1)
def live() -> None:
    try:
        state = orch.tick()
    except Exception as e:  # never let a hiccup blank the screen in front of judges
        st.warning(f"Telemetry hiccup — retrying ({type(e).__name__})")
        return
    (live_apple if APPLE else live_glass if GLASS else live_classic)(state)


live()
