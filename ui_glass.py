"""Track 4 — "glass" theme for the NOC dashboard: dark mauve glass, pill controls, springy motion.

Pure HTML/SVG builders (no Streamlit imports => unit-testable), like ui_components.
The classic look stays in ui_components and is one switch away (NETOPS_THEME=classic or the sidebar toggle).
All model/LLM-originated text is HTML-escaped. No external fonts, scripts or images: works offline.
"""
from __future__ import annotations

import html
import math
import os

import ui_components as classic

# palette: status colours are brighter than the classic ones so they read on a projector,
# and every status also carries an icon + word, so nothing depends on colour alone.
GREEN, AMBER, RED, BLUE, GREY = "#4ade80", "#fbbf24", "#f87171", "#7dd3fc", "#6b6372"
MAUVE, PINK, TEXT, MUTED = "#c79bc9", "#e6a6d8", "#f4eef6", "#b3a7b8"
STATUS = {"ok": (GREEN, "✓", "OK"), "mitigated": (BLUE, "↻", "MITIGATED"), "warn": (AMBER, "!", "WARNING"),
          "critical": (RED, "✕", "CRITICAL")}
BANNER = {"HEALTHY": (GREEN, "✓", "All systems nominal"), "ANOMALY": (RED, "✕", "Anomaly detected, Tier-1 triggered"),
          "RESOLVING": (AMBER, "◌", "AI agent is fixing it"), "MITIGATED": (BLUE, "↻", "Traffic restored, crew dispatched"),
          "ESCALATED": (RED, "!", "Automation can't fix this, field crew required")}
LINK = {"up": GREEN, "degraded": AMBER, "down": RED}
SPRING = "cubic-bezier(.34,1.56,.64,1)"
HISTORY_MAX = 90
FLOW_PERIOD_S = 1.0

CSS = """<style>
:root{--bg:#0d0b0f;--glass:rgba(255,255,255,.045);--glass2:rgba(255,255,255,.07);--line:rgba(255,255,255,.09);
--mauve:%(MAUVE)s;--pink:%(PINK)s;--text:%(TEXT)s;--muted:%(MUTED)s;--spring:%(SPRING)s}
html,body,[data-testid="stAppViewContainer"]{font-size:18px}
[data-testid="stAppViewContainer"],.stApp{color:var(--text);
background:radial-gradient(1100px 600px at 85%% -10%%,rgba(199,155,201,.22),transparent 60%%),
radial-gradient(900px 500px at -10%% 110%%,rgba(230,166,216,.12),transparent 60%%),var(--bg)!important;
font-family:"Poppins","Inter",system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
[data-testid="stHeader"]{background:transparent}
.block-container{padding-top:1.2rem;max-width:1560px}
[data-testid="stSidebar"]{background:rgba(20,16,22,.72);backdrop-filter:blur(18px);border-right:1px solid var(--line)}
[data-testid="stSidebar"] *{color:var(--text)}
.brand{display:flex;align-items:center;gap:.6rem;font-weight:700;font-size:1.25rem;margin:.2rem 0 1rem}
.brand i{width:30px;height:30px;border-radius:10px;background:linear-gradient(135deg,var(--pink),var(--mauve));
box-shadow:0 0 22px rgba(230,166,216,.45);display:inline-block}
.side-h{color:var(--muted);font-size:.72rem;letter-spacing:.14em;text-transform:uppercase;margin:1.1rem 0 .4rem}
/* buttons: pills with a spring on hover and press */
.stButton button{border-radius:999px!important;border:1px solid var(--line)!important;background:var(--glass2)!important;
color:var(--text)!important;font-weight:600;min-height:2.9rem;font-size:1rem;
transition:transform .45s var(--spring),box-shadow .45s var(--spring),background .25s ease,border-color .25s ease}
.stButton button:hover{transform:translateY(-2px) scale(1.04);border-color:rgba(230,166,216,.55)!important;
box-shadow:0 10px 28px -10px rgba(230,166,216,.55);background:rgba(230,166,216,.12)!important}
.stButton button:active{transform:scale(.95);transition-duration:.12s}
.stButton button:focus-visible{outline:3px solid var(--pink)!important;outline-offset:3px}
.stButton button[data-testid="stBaseButton-primary"]{background:linear-gradient(135deg,var(--pink),var(--mauve))!important;color:#1a1020!important;border:0!important}
[data-testid="stSidebar"] .stButton button{justify-content:flex-start;padding-left:1rem}
[data-baseweb="select"]>div{border-radius:14px!important;background:var(--glass2)!important;border-color:var(--line)!important}
/* layout pieces */
.hero{display:flex;align-items:flex-end;justify-content:space-between;gap:1rem;flex-wrap:wrap;margin:.1rem 0 .9rem}
.hero h1{font-size:2.1rem;font-weight:700;margin:0;line-height:1.15;letter-spacing:-.01em}
.hero p{margin:.2rem 0 0;color:var(--muted)}
.card{background:var(--glass);border:1px solid var(--line);border-radius:24px;padding:1rem 1.15rem;
backdrop-filter:blur(14px);box-shadow:0 20px 50px -30px rgba(0,0,0,.8);margin-bottom:1rem;
transition:transform .5s var(--spring),border-color .3s ease}
.card:hover{transform:translateY(-2px);border-color:rgba(255,255,255,.14)}
.card h3{margin:0 0 .6rem;font-size:1.05rem;font-weight:600;color:var(--text);display:flex;justify-content:space-between;align-items:center}
.card h3 small{color:var(--muted);font-weight:500;font-size:.8rem}
.statusbar{display:flex;align-items:center;gap:.7rem;flex-wrap:wrap;margin-bottom:.9rem}
.pill{display:inline-flex;align-items:center;gap:.45rem;padding:.45rem 1.05rem;border-radius:999px;font-weight:700;
letter-spacing:.04em;border:1px solid currentColor;background:rgba(0,0,0,.25)}
.pill .ic{display:inline-grid;place-items:center;width:1.35rem;height:1.35rem;border-radius:50%%;background:currentColor;color:#140f16;font-size:.85rem}
.pill.big{font-size:1.1rem;padding:.55rem 1.3rem}
.tag{display:inline-block;padding:.25rem .75rem;border-radius:999px;font-size:.8rem;background:var(--glass2);color:var(--muted);border:1px solid var(--line)}
.pop{animation:pop .6s var(--spring)}
@keyframes pop{0%%{transform:scale(.7);opacity:.2}100%%{transform:scale(1);opacity:1}}
.breathe{animation:breathe 1.6s ease-in-out infinite}
@keyframes breathe{50%%{box-shadow:0 0 0 8px rgba(251,191,36,0)}0%%,100%%{box-shadow:0 0 0 0 rgba(251,191,36,.35)}}
.kpis{display:grid;grid-template-columns:repeat(5,1fr);gap:.8rem;margin-bottom:1rem}
.kpi{background:var(--glass);border:1px solid var(--line);border-radius:20px;padding:.8rem 1rem;transition:transform .5s var(--spring)}
.kpi:hover{transform:translateY(-3px) scale(1.02)}
.kpi small{color:var(--muted);font-size:.74rem;letter-spacing:.06em;text-transform:uppercase}
.kpi b{display:block;font-size:1.75rem;font-weight:700;font-variant-numeric:tabular-nums;margin-top:.15rem}
.kpi em{font-style:normal;font-size:.8rem;color:var(--muted)}
.focus{border-color:rgba(230,166,216,.35);background:linear-gradient(160deg,rgba(230,166,216,.12),rgba(255,255,255,.03))}
.focus .big{font-size:2.2rem;font-weight:700;line-height:1;margin:.3rem 0}
.focus .grid{display:grid;grid-template-columns:repeat(3,1fr);gap:.5rem;margin-top:.7rem}
.focus .grid span{background:rgba(0,0,0,.22);border-radius:14px;padding:.45rem .6rem;color:var(--muted);font-size:.78rem}
.focus .grid b{display:block;color:var(--text);font-size:1.1rem}
.towers{display:grid;grid-template-columns:repeat(4,1fr);gap:.8rem}
.tc{background:var(--glass);border:1px solid var(--line);border-radius:20px;padding:.7rem .8rem;position:relative;overflow:hidden;
transition:transform .5s var(--spring)}
.tc:hover{transform:translateY(-3px)}
.tc:before{content:"";position:absolute;inset:0 0 auto 0;height:3px;background:var(--c)}
.tc-h{display:flex;justify-content:space-between;align-items:center;font-size:1.1rem}
.tc .pill{font-size:.72rem;padding:.2rem .6rem;color:var(--c)}.tc .pill .ic{width:1rem;height:1rem;font-size:.65rem}
.gauges{display:flex;justify-content:space-around}
.tc-s{display:grid;grid-template-columns:repeat(3,1fr);gap:.2rem;font-size:.72rem;color:var(--muted);text-align:center}
.tc-s b{display:block;color:var(--text);font-size:.95rem}
.bar{height:6px;background:rgba(255,255,255,.08);border-radius:3px;margin-top:.45rem;overflow:hidden}
.bar i{display:block;height:100%%;border-radius:3px;transition:width .8s var(--spring)}
.flow{stroke-dasharray:7 9;animation:dash %(FLOW)ss linear infinite}
@keyframes dash{to{stroke-dashoffset:-16}}
.ring{animation:ring 1.4s ease-in-out infinite;transform-box:fill-box;transform-origin:center}
@keyframes ring{50%%{opacity:.35}}
.feed{max-height:600px;overflow-y:auto;padding-right:.3rem}
.ev{padding:.5rem .7rem;border-left:3px solid var(--line);margin-bottom:.45rem;background:rgba(0,0,0,.22);border-radius:0 14px 14px 0;font-size:.9rem;color:var(--text)}
.ev.incident{border-color:%(RED)s}.ev.reasoning{border-color:var(--mauve)}.ev.tool_call{border-color:var(--pink)}
.ev.tool_result{border-color:%(GREEN)s;margin-left:1rem}.ev.tool_result.bad{border-color:%(AMBER)s}
.ev.rca{border-color:%(BLUE)s;background:rgba(125,211,252,.08)}
.mono{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:.8rem;color:var(--muted)}.ts{opacity:.8}
.fn{color:var(--pink);font-weight:700}
.alert{background:rgba(0,0,0,.25);border:1px solid var(--line);border-left:6px solid %(AMBER)s;border-radius:18px;padding:.7rem .9rem;margin-bottom:.7rem}
.alert.critical{border-left-color:%(RED)s}.alert.info{border-left-color:%(BLUE)s}
.alert h4{margin:0 0 .25rem;font-size:1rem}.alert .crew{margin-top:.3rem;color:#fde68a}.alert small{color:var(--muted)}
.new{animation:enter .7s var(--spring) both}
@keyframes enter{from{opacity:0;transform:translateY(-10px) scale(.97)}}
.empty{color:var(--muted);border:1px dashed var(--line);border-radius:18px;padding:1.1rem;text-align:center}
.chart .pt .tip{opacity:0;transition:opacity .15s ease}
.chart .pt:hover .tip{opacity:1}
.chart .pt:hover .dot{r:6}
.chart .dot{transition:r .35s var(--spring)}
.legend{display:flex;gap:1rem;font-size:.8rem;color:var(--muted)}
@media (prefers-reduced-motion: reduce){*,*:before,*:after{animation:none!important;transition:none!important}}
@media (max-width:1100px){.kpis{grid-template-columns:repeat(3,1fr)}.towers{grid-template-columns:repeat(2,1fr)}}
</style>""" % {"MAUVE": MAUVE, "PINK": PINK, "TEXT": TEXT, "MUTED": MUTED, "SPRING": SPRING, "FLOW": FLOW_PERIOD_S,
               "RED": RED, "GREEN": GREEN, "AMBER": AMBER, "BLUE": BLUE}


# --- theme choice -------------------------------------------------------------------------------
def default_theme() -> str:
    """'glass' (new) unless NETOPS_THEME=classic. Anything unknown falls back to glass."""
    return "classic" if os.getenv("NETOPS_THEME", "glass").strip().lower() == "classic" else "glass"


# --- pure state helpers (the app keeps these in st.session_state) ------------------------------
def delivered_pct(snap: dict) -> float:
    """Share of traffic getting through: 100 minus the worst packet loss on any link."""
    return round(max(0.0, 100.0 - max(l["packet_loss_pct"] for l in snap["links"])), 2)


def push_history(hist: list[dict], state: dict, clock: str, limit: int = HISTORY_MAX) -> list[dict]:
    """Append one point for this tick and keep the last `limit`. Returns a new list (input untouched)."""
    point = {"t": clock, "v": delivered_pct(state["snapshot"]), "status": state["status"]}
    return (list(hist) + [point])[-max(1, limit):]


def focus_link(snap: dict, t1: dict) -> dict | None:
    """The one span the audience should look at: a broken/affected link, else one the agent is still working around."""
    links = {l["id"]: l for l in snap["links"]}
    affected = [links[a] for a in t1.get("affected", []) if a in links]
    for pick in (
        [l for l in affected if l["state"] == "down"], affected,
        [l for l in snap["links"] if l["state"] != "up"],
        [l for l in snap["links"] if l["rerouted"] or l["qos_policy"]],
    ):
        if pick:
            return pick[0]
    return None


def flow_delay(now_s: float) -> str:
    """Negative animation-delay so the dashed flow keeps its phase across the 1 s re-render (no visible restart)."""
    return f"-{now_s % FLOW_PERIOD_S:.2f}s"


# --- builders -----------------------------------------------------------------------------------
def _pill(color: str, icon: str, word: str, cls: str = "") -> str:
    return f'<span class="pill {cls}" style="color:{color}"><span class="ic" aria-hidden="true">{icon}</span>{html.escape(word)}</span>'


def statusbar(status: str, scenario: str, mode: dict, changed: bool = False) -> str:
    color, icon, msg = BANNER[status]
    cls = "big" + (" pop" if changed else "") + (" breathe" if status == "RESOLVING" else "")
    ai = f'Tier-1 {mode["tier1"]} · Tier-2 {mode["tier2"]}' + (" · offline demo mode" if mode["forced_mock"] else "")
    return (f'<div class="statusbar" role="status" aria-live="polite">{_pill(color, icon, status, cls)}'
            f'<span style="font-size:1.1rem">{html.escape(msg)}</span>'
            f'<span class="tag">scenario: {html.escape(scenario)}</span><span class="tag">{html.escape(ai)}</span></div>')


def kpi_strip(snap: dict, alerts: list[dict]) -> str:
    worst = max(l["packet_loss_pct"] for l in snap["links"])
    down = sum(l["state"] == "down" for l in snap["links"])
    rer = sum(bool(l["rerouted"]) for l in snap["links"])
    qos = sum(bool(l["qos_policy"]) for l in snap["links"])
    items = [("Traffic delivered", f"{delivered_pct(snap):g}%", RED if worst >= 1 else GREEN, "✕ losing packets" if worst >= 1 else "✓ no loss"),
             ("Spans down", str(down), RED if down else GREEN, "✕ fiber dark" if down else "✓ all lit"),
             ("Active reroutes", str(rer), BLUE if rer else TEXT, "↻ via backup" if rer else "none"),
             ("QoS policies", str(qos), BLUE if qos else TEXT, "↻ bulk throttled" if qos else "none"),
             ("Field alerts", str(len(alerts)), AMBER if alerts else TEXT, "! crew notified" if alerts else "none")]
    return '<div class="kpis">' + "".join(
        f'<div class="kpi"><small>{k}</small><b style="color:{c}">{v}</b><em>{n}</em></div>' for k, v, c, n in items) + "</div>"


def focus_card(link: dict | None, t1: dict, status: str) -> str:
    if link is None:
        return ('<div class="card focus"><h3>Focus <small>live</small></h3>'
                f'{_pill(GREEN, "✓", "ALL SPANS HEALTHY")}'
                '<p style="color:var(--muted);margin:.6rem 0 0">Press a fault button or keys 1 to 4. The broken link shows up here first.</p></div>')
    lc = LINK[link["state"]]
    word = {"down": "CUT", "degraded": "DEGRADED", "up": "UP"}[link["state"]]
    icon = {"down": "✕", "degraded": "!", "up": "✓"}[link["state"]]
    if link["rerouted"]:
        lc, icon, word = BLUE, "↻", "REROUTED"
    elif link["qos_policy"]:
        lc, icon, word = BLUE, "↻", "QOS APPLIED"
    cause = t1.get("suspected_cause", "unknown") if t1.get("anomaly") else "handled"
    return (f'<div class="card focus"><h3>Focus <small>{html.escape(status.lower())}</small></h3>'
            f'<div class="big">{html.escape(link["id"])}<span style="font-size:1rem;color:var(--muted)"> · {html.escape(link["role"])} span</span></div>'
            f'{_pill(lc, icon, word)} <span class="tag">cause: {html.escape(str(cause))}</span>'
            f'<div class="grid"><span>Rx power<b>{link["rx_dbm"]:g} dBm</b></span><span>Loss<b>{link["packet_loss_pct"]:g}%</b></span>'
            f'<span>Load<b>{link["utilization_pct"]:.0f}%</b></span></div></div>')


def topology_svg(snap: dict, focus: str | None = None, now_s: float = 0.0) -> str:
    towers = {t["id"]: t for t in snap["towers"]}
    delay = flow_delay(now_s)
    p = ['<svg viewBox="0 0 500 320" xmlns="http://www.w3.org/2000/svg" style="width:100%;max-height:400px" '
         'role="img" aria-label="Network topology">']
    for l in snap["links"]:
        (x1, y1), (x2, y2) = classic.POS[l["from"]], classic.POS[l["to"]]
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        idle = l["rerouted"] and l["role"] == "primary"
        color = GREY if idle else (BLUE if l["role"] == "backup" and l["utilization_pct"] > 40 else LINK[l["state"]])
        flowing = l["state"] != "down" and not idle and l["utilization_pct"] > 0
        dash = ' stroke-dasharray="3 7"' if (l["state"] == "down" or idle) else ""
        w = 3 + min(l["utilization_pct"], 100) / 25
        if l["id"] == focus:
            p.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{PINK}" stroke-width="{w + 12:.1f}" '
                     f'stroke-linecap="round" opacity=".28" class="ring"/>')
        p.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{w:.1f}" stroke-linecap="round"'
                 + (f' class="flow" style="animation-delay:{delay}"' if flowing else "") + f'{dash} opacity="{0.55 if idle else 1}"/>')
        tag = "✕ CUT" if l["state"] == "down" else "↷ REROUTED" if idle else f'{l["utilization_pct"]:.0f}%'
        stroke = PINK if l["id"] == focus else color
        p.append(f'<rect x="{mx - 62}" y="{my - 20}" width="124" height="40" rx="14" fill="#151017" stroke="{stroke}"/>'
                 f'<text x="{mx}" y="{my - 5}" font-size="11" text-anchor="middle" fill="{MUTED}">{l["id"]}{" · backup" if l["role"] == "backup" else ""}</text>'
                 f'<text x="{mx}" y="{my + 12}" font-size="12" font-weight="700" text-anchor="middle" fill="{color}">{l["rx_dbm"]:g} dBm · {tag}</text>')
    for tid, (x, y) in classic.POS.items():
        c, icon, _ = STATUS[towers[tid]["status"]]
        p.append(f'<circle cx="{x}" cy="{y}" r="32" fill="{c}" opacity=".16"/>'
                 f'<circle cx="{x}" cy="{y}" r="24" fill="#151017" stroke="{c}" stroke-width="3"/>'
                 f'<text x="{x}" y="{y + 5}" font-size="15" font-weight="800" text-anchor="middle" fill="{c}">{tid}</text>'
                 f'<text x="{x + 20}" y="{y - 16}" font-size="13" font-weight="800" text-anchor="middle" fill="{c}">{icon}</text>')
    p.append("</svg>")
    return "".join(p)


def tower_card(t: dict) -> str:
    c, icon, word = STATUS[t["status"]]
    load = max(0, min(100, t["load_pct"]))
    return (f'<div class="tc" style="--c:{c}"><div class="tc-h"><b>{html.escape(t["id"])}</b>{_pill(c, icon, word)}</div>'
            f'<div class="gauges">{classic.rx_gauge(t["rx_dbm"])}{classic.crc_gauge(t["crc_error_rate"])}</div>'
            f'<div class="tc-s"><span>Loss<b>{t["packet_loss_pct"]}%</b></span><span>Latency<b>{t["latency_ms"]} ms</b></span>'
            f'<span>Load<b>{t["load_pct"]}%</b></span></div>'
            f'<div class="bar"><i style="width:{load}%;background:{AMBER if load > 90 else c}"></i></div></div>')


def tower_grid(snap: dict) -> str:
    return '<div class="towers">' + "".join(tower_card(t) for t in snap["towers"]) + "</div>"


def _smooth(points: list[tuple[float, float]]) -> str:
    """Catmull-Rom through the points, written as cubic Béziers: one smooth line, no overshoot past the ends."""
    if len(points) == 1:
        x, y = points[0]
        return f"M{x:.1f} {y:.1f}"
    d = [f"M{points[0][0]:.1f} {points[0][1]:.1f}"]
    for i in range(len(points) - 1):
        p0 = points[max(i - 1, 0)]
        p1, p2 = points[i], points[i + 1]
        p3 = points[min(i + 2, len(points) - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d.append(f"C{c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}")
    return "".join(d)


def history_chart(hist: list[dict], w: int = 760, h: int = 230) -> str:
    """One big smooth area chart of traffic delivered, with a hover tooltip on every point (pure CSS, no JS)."""
    if not hist:
        return '<div class="empty">The chart fills in as the network runs.</div>'
    pad_l, pad_r, pad_t, pad_b = 46, 16, 16, 28
    lo = min(80.0, math.floor(min(p["v"] for p in hist) / 10) * 10)
    n = len(hist)
    step = (w - pad_l - pad_r) / max(n - 1, 1)

    def xy(i: int, v: float) -> tuple[float, float]:
        return pad_l + i * step, pad_t + (100 - v) / (100 - lo) * (h - pad_t - pad_b)

    pts = [xy(i, p["v"]) for i, p in enumerate(hist)]
    line = _smooth(pts)
    base = h - pad_b
    area = f"{line}L{pts[-1][0]:.1f} {base}L{pts[0][0]:.1f} {base}Z"
    s = [f'<svg class="chart" viewBox="0 0 {w} {h}" style="width:100%;height:auto" role="img" '
         f'aria-label="Traffic delivered over the last {n} seconds, now {hist[-1]["v"]:g} percent">',
         f'<defs><linearGradient id="gfill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{PINK}" stop-opacity=".45"/>'
         f'<stop offset="1" stop-color="{PINK}" stop-opacity="0"/></linearGradient></defs>']
    for v in (100, (100 + lo) / 2, lo):
        _, y = xy(0, v)
        s.append(f'<line x1="{pad_l}" y1="{y:.1f}" x2="{w - pad_r}" y2="{y:.1f}" stroke="rgba(255,255,255,.07)"/>'
                 f'<text x="{pad_l - 8}" y="{y + 4:.1f}" font-size="11" text-anchor="end" fill="{MUTED}">{v:g}%</text>')
    s.append(f'<path d="{area}" fill="url(#gfill)"/><path d="{line}" fill="none" stroke="{PINK}" stroke-width="3" stroke-linecap="round"/>')
    s.append(f'<text x="{pad_l}" y="{h - 6}" font-size="11" fill="{MUTED}">{html.escape(hist[0]["t"])}</text>'
             f'<text x="{w - pad_r}" y="{h - 6}" font-size="11" text-anchor="end" fill="{MUTED}">{html.escape(hist[-1]["t"])}</text>')
    for i, (p, (x, y)) in enumerate(zip(hist, pts, strict=True)):
        c = BANNER[p["status"]][0]
        tx = min(max(x - 70, pad_l), w - pad_r - 140)
        ty = y - 62 if y > pad_t + 66 else y + 14
        last = i == n - 1
        s.append(f'<g class="pt"><rect x="{x - step / 2:.1f}" y="{pad_t}" width="{max(step, 4):.1f}" height="{base - pad_t}" fill="transparent"/>'
                 + (f'<circle class="dot" cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{PINK}" stroke="#151017" stroke-width="2"/>' if last else
                    f'<circle class="dot tip" cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{PINK}" stroke="#151017" stroke-width="2"/>')
                 + f'<g class="tip"><line x1="{x:.1f}" y1="{pad_t}" x2="{x:.1f}" y2="{base}" stroke="rgba(255,255,255,.25)" stroke-dasharray="3 4"/>'
                 f'<rect x="{tx:.1f}" y="{ty:.1f}" width="140" height="48" rx="12" fill="#221a25" stroke="rgba(255,255,255,.15)"/>'
                 f'<text x="{tx + 12:.1f}" y="{ty + 19:.1f}" font-size="12" fill="{MUTED}">{html.escape(p["t"])}</text>'
                 f'<text x="{tx + 12:.1f}" y="{ty + 37:.1f}" font-size="14" font-weight="700" fill="{TEXT}">{p["v"]:g}% '
                 f'<tspan fill="{c}" font-size="11">{html.escape(p["status"])}</tspan></text></g></g>')
    s.append("</svg>")
    return "".join(s)


def feed(entries: list[dict], running: bool, seen: int = 0) -> str:
    out = classic.feed(entries, running)
    if not entries:
        return out
    total = len(entries)
    parts = out.split('<div class="ev ')
    head, items = parts[0], parts[1:]
    rebuilt = [head]
    for k, item in enumerate(items):  # items are newest first
        is_new = total - k > seen
        rebuilt.append(('<div class="ev new ' if is_new else '<div class="ev ') + item)
    out = "".join(rebuilt)
    return out.replace('⏳ agent working…', '<span class="pill breathe" style="color:%s;font-size:.8rem;padding:.2rem .7rem">'
                                           '<span class="ic">◌</span>AI agent working</span>' % AMBER)


def alerts_html(alerts: list[dict], seen: int = 0) -> str:
    if not alerts:
        return '<div class="empty">No field alerts dispatched.</div>'
    out = []
    total = len(alerts)
    for k, a in enumerate(reversed(alerts)):
        kind = "critical" if a["severity"] == "critical" else "info" if a["action_needed"] == "qos" else ""
        icon = "✕" if kind == "critical" else "↻" if kind == "info" else "!"
        new = " new" if total - k > seen else ""
        out.append(f'<div class="alert {kind}{new}"><h4>{icon} {html.escape(a["title"])} · {html.escape(a["span"])}</h4>'
                   f'<div>{html.escape(a["summary"])}</div><div class="crew"><b>Crew:</b> {html.escape(a["crew_instruction"])}</div>'
                   f'<small>{html.escape(a["ts"])} · {html.escape(a["severity"].upper())}</small></div>')
    return "".join(out)


def card(title: str, body: str, note: str = "") -> str:
    return f'<div class="card"><h3>{html.escape(title)}<small>{html.escape(note)}</small></h3>{body}</div>'
