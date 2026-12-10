"""Track 4 — NOC-grade live dashboard.  Run: streamlit run main.py   (offline-safe: make demo)"""
import os

import streamlit as st
import streamlit.components.v1 as components

import agent
import orchestrator as orch
import simulator as sim
import ui_components as ui

st.set_page_config(page_title="Hybrid-AI NetOps", page_icon="📡", layout="wide")
st.markdown(ui.CSS, unsafe_allow_html=True)
components.html(ui.SHORTCUT_JS, height=0)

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
st.sidebar.header("Controls")
demo = st.sidebar.toggle("Offline demo mode (no external AI)", value=os.getenv("FORCE_MOCK_AI", "false").lower() == "true",
                         help="Use the deterministic planner + rules. Identical UI, immune to Wi-Fi/API problems.")
os.environ["FORCE_MOCK_AI"] = "true" if demo else "false"
span = st.sidebar.selectbox("Target span for fiber faults", sim.PRIMARIES, index=1)
st.sidebar.markdown("**Judge scenarios**")
for name in sim.JUDGE_SCENARIOS:
    st.sidebar.button(name, key=f"j-{name}", on_click=judge, args=(name,), use_container_width=True)
st.sidebar.caption("Shortcuts: **1** snap · **2** bend · **3** flood · **4** saturate backup · **R** reset")

st.title("📡 Autonomous NetOps & Optical Self-Healing")
c = st.columns(5)
c[0].button("✂️ Snap Fiber", on_click=inject, args=("fiber_cut", span), use_container_width=True)
c[1].button("🌀 Bend Cable", on_click=inject, args=("bent_fiber", span), use_container_width=True)
c[2].button("🌊 Flood Traffic", on_click=inject, args=("traffic_surge", None), use_container_width=True)
c[3].button("🔋 Saturate Backup", on_click=inject, args=("saturated_backup", None), use_container_width=True)
c[4].button("♻️ Reset", on_click=reset_all, type="primary", use_container_width=True)


@st.fragment(run_every=1)
def live() -> None:
    try:
        state = orch.tick()
    except Exception as e:  # never let a hiccup blank the screen in front of judges
        st.warning(f"Telemetry hiccup — retrying ({type(e).__name__})")
        return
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


live()
