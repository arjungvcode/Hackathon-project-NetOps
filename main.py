"""Track 4 — NOC-grade live dashboard.  Run: streamlit run main.py   (offline-safe: make demo)"""
import os
import time

import streamlit as st
import streamlit.components.v1 as components

import agent
import orchestrator as orch
import simulator as sim
import ui_components as ui
import ui_glass as g

st.set_page_config(page_title="Hybrid-AI NetOps", page_icon="📡", layout="wide")

FAULT_LABEL = {"fiber_cut": "Fiber snapped", "bent_fiber": "Cable bent", "traffic_surge": "Traffic flood",
               "saturated_backup": "Backup saturated"}


def inject(fault: str, link: str | None) -> None:
    try:
        sim.inject_fault(fault, link)
        st.toast(f"{FAULT_LABEL[fault]}{' on ' + link if link else ''}", icon="⚡")
    except ValueError as e:
        st.toast(str(e), icon="⚠️")


def reset_all() -> None:
    orch.reset()
    st.toast("Network reset to healthy", icon="♻️")


def judge(name: str) -> None:
    orch.run_judge_scenario(name)
    st.toast(f"Scenario: {name}", icon="🎯")


# --- sidebar -----------------------------------------------------------------------------------
# The theme switch is read first so the whole page is drawn in one look. Classic = the pre-redesign UI, kept as a backup.
classic_look = st.session_state.get("classic_look", g.default_theme() == "classic")
GLASS = not classic_look
st.markdown(g.CSS if GLASS else ui.CSS, unsafe_allow_html=True)
components.html(ui.SHORTCUT_JS, height=0)

if GLASS:
    st.sidebar.markdown('<div class="brand"><i></i>NetOps</div><div class="side-h">Controls</div>', unsafe_allow_html=True)
else:
    st.sidebar.header("Controls")
demo = st.sidebar.toggle("Offline demo mode (no external AI)", value=os.getenv("FORCE_MOCK_AI", "false").lower() == "true",
                         help="Use the deterministic planner + rules. Identical UI, immune to Wi-Fi/API problems.")
os.environ["FORCE_MOCK_AI"] = "true" if demo else "false"
span = st.sidebar.selectbox("Target span for fiber faults", sim.PRIMARIES, index=1)
if GLASS:
    st.sidebar.markdown('<div class="side-h">Judge scenarios</div>', unsafe_allow_html=True)
else:
    st.sidebar.markdown("**Judge scenarios**")
for name in sim.JUDGE_SCENARIOS:
    st.sidebar.button(name, key=f"j-{name}", on_click=judge, args=(name,), use_container_width=True,
                      icon=":material/play_circle:" if GLASS else None)
st.sidebar.caption("Shortcuts: **1** snap · **2** bend · **3** flood · **4** saturate backup · **R** reset")
if GLASS:
    st.sidebar.markdown('<div class="side-h">Appearance</div>', unsafe_allow_html=True)
st.sidebar.toggle("Classic look (backup)", key="classic_look", value=classic_look,
                  help="Switch back to the pre-redesign dashboard. NETOPS_THEME=classic makes it the default.")

FAULTS = [("Snap Fiber", "✂️", ":material/content_cut:", "fiber_cut", span), ("Bend Cable", "🌀", ":material/gesture:", "bent_fiber", span),
          ("Flood Traffic", "🌊", ":material/waves:", "traffic_surge", None),
          ("Saturate Backup", "🔋", ":material/battery_alert:", "saturated_backup", None)]


def fault_buttons() -> None:
    c = st.columns(5)
    for col, (label, emoji, icon, fault, target) in zip(c, FAULTS, strict=False):
        if GLASS:
            col.button(label, icon=icon, on_click=inject, args=(fault, target), use_container_width=True)
        else:
            col.button(f"{emoji} {label}", on_click=inject, args=(fault, target), use_container_width=True)
    c[4].button("Reset" if GLASS else "♻️ Reset", icon=":material/restart_alt:" if GLASS else None, on_click=reset_all,
                type="primary", use_container_width=True)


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


if GLASS:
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
    (live_glass if GLASS else live_classic)(state)


live()
