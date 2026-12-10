"""Track 4 — live NetOps dashboard.  Run: streamlit run main.py"""
import json

import streamlit as st

import orchestrator as orch
import simulator as sim

st.set_page_config(page_title="Hybrid-AI NetOps", page_icon="📡", layout="wide")

STATUS_STYLE = {"HEALTHY": ("#16a34a", "All systems nominal"), "ANOMALY": ("#dc2626", "Anomaly detected"),
                "RESOLVING": ("#d97706", "AI agent resolving…"), "MITIGATED": ("#2563eb", "Mitigated — crew dispatched"),
                "ESCALATED": ("#b91c1c", "Escalated — field crew required")}
TOWER_COLOR = {"ok": "#16a34a", "mitigated": "#2563eb", "warn": "#d97706", "critical": "#dc2626"}
LINK_COLOR = {"up": "#16a34a", "degraded": "#d97706", "down": "#dc2626"}
POS = {"T1": (90, 70), "T2": (410, 70), "T3": (410, 250), "T4": (90, 250)}
STEP_ICON = {"incident": "🚨", "reasoning": "🧠", "tool_call": "🔧", "tool_result": "✅", "rca": "📋"}

st.markdown("""<style>
.block-container{padding-top:1.2rem}
.badge{display:inline-block;padding:.35rem .9rem;border-radius:999px;color:#fff;font-weight:700;letter-spacing:.02em}
.card{border-left:6px solid #d97706;background:#fffbeb;padding:.7rem .9rem;border-radius:8px;margin-bottom:.6rem;color:#1f2937}
.card.critical{border-color:#dc2626;background:#fef2f2}
.card.info{border-color:#2563eb;background:#eff6ff}
.card h4{margin:0 0 .2rem 0;font-size:1rem}.card small{color:#6b7280}
.logline{padding:.25rem 0;border-bottom:1px solid #e5e7eb;font-size:.9rem}
.mono{font-family:ui-monospace,Menlo,monospace;font-size:.8rem;color:#475569}
</style>""", unsafe_allow_html=True)


def topology_svg(snap: dict) -> str:
    towers = {t["id"]: t for t in snap["towers"]}
    parts = ['<svg viewBox="0 0 500 320" xmlns="http://www.w3.org/2000/svg" style="width:100%;max-height:340px">']
    for l in snap["links"]:
        (x1, y1), (x2, y2) = POS[l["from"]], POS[l["to"]]
        color = "#2563eb" if l["rerouted"] else LINK_COLOR[l["state"]]
        dash = ' stroke-dasharray="8 6"' if l["role"] == "backup" else ""
        width = 7 if (l["role"] == "backup" and l["utilization_pct"] > 50) else 4
        parts.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{width}"{dash}/>')
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        label = f'{l["id"]} · {l["rx_dbm"]} dBm · {l["utilization_pct"]:.0f}%'
        parts.append(f'<rect x="{mx-62}" y="{my-11}" width="124" height="22" rx="6" fill="#fff" stroke="{color}"/>'
                     f'<text x="{mx}" y="{my+4}" font-size="11" text-anchor="middle" fill="#111827">{label}</text>')
    for tid, (x, y) in POS.items():
        c = TOWER_COLOR[towers[tid]["status"]]
        parts.append(f'<circle cx="{x}" cy="{y}" r="26" fill="{c}" stroke="#fff" stroke-width="3"/>'
                     f'<text x="{x}" y="{y+5}" font-size="15" font-weight="700" text-anchor="middle" fill="#fff">{tid}</text>')
    parts.append("</svg>")
    return "".join(parts)


def render_log(entries: list[dict], running: bool) -> None:
    if not entries:
        st.info("Waiting for an incident. Press a fault button — the agent's reasoning and tool calls stream here live.")
        return
    for e in reversed(entries[-60:]):
        icon = STEP_ICON.get(e["step"], "•")
        if e["step"] == "tool_call":
            body = f'<b>{e["name"]}</b> <span class="mono">{json.dumps(e["args"])}</span>'
        elif e["step"] == "tool_result":
            r = e["result"]
            tag = "verified" if r["verified"] else ("ROLLED BACK" if r["rolled_back"] else ("ok" if r["ok"] else "refused"))
            icon = "✅" if r["ok"] else ("↩️" if r["rolled_back"] else "⛔")
            detail = r["details"].get("reason") or r["details"].get("note") or (
                f'post-fix loss {r["details"]["post_fix_loss_pct"]}%' if "post_fix_loss_pct" in r["details"] else "")
            body = f'<b>{e["name"]}</b> → {tag} <span class="mono">{detail}</span>'
        else:
            body = e.get("text", "")
        st.markdown(f'<div class="logline">{icon} <span class="mono">{e["ts"]}</span> {body}</div>', unsafe_allow_html=True)
    if running:
        st.caption("⏳ agent working…")


def render_alerts(alerts: list[dict]) -> None:
    if not alerts:
        st.caption("No field alerts dispatched.")
    for a in reversed(alerts):
        kind = "critical" if a["severity"] == "critical" else ("info" if a["action_needed"] == "qos" else "")
        st.markdown(f'<div class="card {kind}"><h4>{a["title"]} — {a["span"]}</h4><div>{a["summary"]}</div>'
                    f'<div><b>Crew:</b> {a["crew_instruction"]}</div><small>{a["ts"]}</small></div>', unsafe_allow_html=True)


def inject(fault: str, link: str | None) -> None:
    try:
        sim.inject_fault(fault, link)
    except ValueError as e:
        st.toast(str(e), icon="⚠️")


def reset_all() -> None:
    orch.reset()
    st.toast("Network reset to healthy", icon="♻️")


st.title("📡 Autonomous NetOps & Optical Self-Healing")
span = st.sidebar.selectbox("Target span for fiber faults", sim.PRIMARIES, index=1)
st.sidebar.markdown("**Judge scenarios**")
for name in sim.JUDGE_SCENARIOS:
    st.sidebar.button(name, key=f"j-{name}", on_click=orch.run_judge_scenario, args=(name,), use_container_width=True)
st.sidebar.caption("Tower colours: green ok · blue mitigated · amber warn · red critical. Dashed = backup path.")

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
    except Exception as e:  # keep the demo alive no matter what
        st.error(f"Telemetry hiccup — retrying ({e})")
        return
    snap, status = state["snapshot"], state["status"]
    color, msg = STATUS_STYLE[status]
    st.markdown(f'<span class="badge" style="background:{color}">{status}</span> &nbsp; {msg} &nbsp;·&nbsp; '
                f'scenario: <code>{snap["scenario"]}</code>', unsafe_allow_html=True)
    left, right = st.columns([3, 2])
    with left:
        st.markdown(topology_svg(snap), unsafe_allow_html=True)
        for col, t in zip(st.columns(4), snap["towers"], strict=True):
            with col:
                st.markdown(f'**{t["id"]}** <span style="color:{TOWER_COLOR[t["status"]]}">● {t["status"]}</span>', unsafe_allow_html=True)
                st.metric("Rx (dBm)", t["rx_dbm"], help=f'Tx {t["tx_dbm"]} dBm')
                st.caption(f'Loss {t["packet_loss_pct"]}% · {t["latency_ms"]} ms · load {t["load_pct"]}%  \nCRC {t["crc_error_rate"]}')
        st.subheader("Field alerts / RCA")
        render_alerts(state["alerts"])
    with right:
        st.subheader("AI reasoning & tool calls")
        render_log(state["log"], state["running"])


live()
