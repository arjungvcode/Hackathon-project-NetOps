"""Track 4 — the "apple" look: macOS dark-mode window, system type scale, one blue accent, system status colours.

Pure HTML/SVG builders (no Streamlit imports => unit-testable). Earlier looks stay as rollbacks:
ui_glass (mauve glass) and ui_components (the original). Choose with NETOPS_THEME=apple|glass|classic
or the Look menu in the sidebar.

Design notes
- Operate surface: the screen is a working console first. Standard controls, grouped lists and tables.
- Signature move: light travelling through the fiber. A healthy span carries moving pulses, a cut span
  goes dark at the break, and the backup lights up when traffic moves onto it.
- Status is never colour alone: every state has a word and a drawn icon.
- One accent (system blue) for interaction and the chart; system green/orange/red only where they mean state.
- No external fonts, scripts or images, so it works with no Wi-Fi.
All model/LLM-originated text is HTML-escaped.
"""
from __future__ import annotations

import html
import json
import math
import os

POS = {"T1": (110, 86), "T2": (530, 86), "T3": (530, 290), "T4": (110, 290)}

# macOS / iOS dark-mode system colours
BG, PANEL, RAISED = "#101012", "#1c1c1e", "#2c2c2e"
LABEL, SECOND, THIRD = "#f5f5f7", "#a1a1a6", "#8e8e93"
SEP = "rgba(84,84,88,.6)"
BLUE, GREEN, ORANGE, RED, YELLOW, TEAL = "#0a84ff", "#30d158", "#ff9f0a", "#ff453a", "#ffd60a", "#64d2ff"
FIBER = "#3a3a3c"
FLOW_PERIOD_S = 1.2
HISTORY_MAX = 90

# word + colour + icon for every state, so nothing depends on colour alone
TOWER_STATE = {"ok": ("Healthy", GREEN, "check"), "mitigated": ("Protected", BLUE, "shield"),
               "warn": ("Degraded", ORANGE, "warn"), "critical": ("Down", RED, "x")}
STATUS = {"HEALTHY": ("All systems normal", GREEN, "check"),
          "ANOMALY": ("Fault detected", RED, "x"),
          "RESOLVING": ("AI agent is fixing it", ORANGE, "spinner"),
          "MITIGATED": ("Traffic restored, crew dispatched", BLUE, "shield"),
          "ESCALATED": ("Needs a field crew", RED, "warn")}

# SF Symbols-like icons, one 1.8 stroke, drawn on a 24 grid
_ICON = {
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "x": '<path d="M6.5 6.5l11 11M17.5 6.5l-11 11"/>',
    "warn": '<path d="M12 3.8l9 15.7H3z"/><path d="M12 10v4.2M12 17.2v.1"/>',
    "shield": '<path d="M12 3l7.5 3v5.5c0 4.6-3.2 8.2-7.5 9.5-4.3-1.3-7.5-4.9-7.5-9.5V6z"/><path d="M8.8 12.2l2.3 2.3 4.2-4.4"/>',
    "spinner": '<path d="M12 3.5a8.5 8.5 0 1 1-8.5 8.5"/>',
    "bolt": '<path d="M13 2.5L5 13.5h6l-1 8 8-11h-6z"/>',
    "brain": '<path d="M9 4.5a3 3 0 0 0-3 3 3 3 0 0 0-1.5 5.3A3.2 3.2 0 0 0 9 18.5V4.5zM15 4.5a3 3 0 0 1 3 3 3 3 0 0 1 1.5 5.3 3.2 3.2 0 0 1-4.5 5.7V4.5z"/>',
    "wrench": '<path d="M14.5 5.5a4 4 0 0 0 4.8 5.2l-8.6 8.6a2 2 0 0 1-2.9-2.9l8.6-8.6a4 4 0 0 0-1.9-2.3z"/>',
    "return": '<path d="M9 14l-4-4 4-4"/><path d="M5 10h9a5 5 0 0 1 0 10h-2"/>',
    "doc": '<path d="M7 3h7l4 4v14H7z"/><path d="M14 3v4h4M10 12h5M10 16h5"/>',
    "person": '<circle cx="12" cy="8" r="3.5"/><path d="M5 20c1.2-3.6 3.8-5.5 7-5.5s5.8 1.9 7 5.5"/>',
}
STEP = {"incident": ("bolt", RED), "reasoning": ("brain", TEAL), "tool_call": ("wrench", BLUE),
        "tool_result": ("return", SECOND), "rca": ("doc", GREEN)}


def icon(name: str, color: str = "currentColor", size: int = 18, cls: str = "") -> str:
    return (f'<svg class="ic {cls}" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" '
            f'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{_ICON[name]}</svg>')


CSS = """<style>
:root{--bg:%(BG)s;--panel:%(PANEL)s;--raised:%(RAISED)s;--label:%(LABEL)s;--second:%(SECOND)s;--third:%(THIRD)s;
--sep:%(SEP)s;--blue:%(BLUE)s;--green:%(GREEN)s;--orange:%(ORANGE)s;--red:%(RED)s;
--out:cubic-bezier(.16,1,.3,1);--spring:cubic-bezier(.3,1.35,.5,1)}
html,body,.stApp,[data-testid="stAppViewContainer"]{background:var(--bg)!important;color:var(--label);
font-family:-apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI Variable Text","Segoe UI",system-ui,sans-serif;
font-size:17px;-webkit-font-smoothing:antialiased}
[data-testid="stHeader"]{background:transparent}
.block-container{padding:1.6rem 2.2rem 3rem;max-width:1480px}
::selection{background:rgba(10,132,255,.45);color:#fff}
*{scrollbar-color:#48484a transparent;scrollbar-width:thin}
/* sidebar = macOS source list */
[data-testid="stSidebar"]{background:#161618!important;border-right:1px solid var(--sep)}
[data-testid="stSidebar"] [data-testid="stSidebarContent"]{padding-top:.4rem}
[data-testid="stSidebar"] p,[data-testid="stSidebar"] label,[data-testid="stSidebar"] span{color:var(--label)}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p{color:var(--second);font-size:.8rem}
.src-h{color:var(--second);font-size:.78rem;font-weight:600;margin:1.2rem 0 .35rem .15rem}
.app-id{display:flex;align-items:center;gap:.6rem;font-weight:600;font-size:1rem;margin:.2rem 0 .4rem}
.app-id i{width:28px;height:28px;border-radius:7px;background:linear-gradient(180deg,#3a8dff,#0a5bd6);display:grid;place-items:center}
/* buttons: macOS bordered controls with a small spring on release */
.stButton button{border-radius:10px!important;border:0!important;background:rgba(120,120,128,.26)!important;color:var(--label)!important;
min-height:2.75rem;font-size:.95rem;font-weight:600;letter-spacing:-.01em;
transition:background-color .15s ease,transform .35s var(--spring)}
.stButton button:hover{background:rgba(120,120,128,.38)!important}
.stButton button:active{transform:scale(.96);transition:transform .08s ease-out}
.stButton button:focus-visible{outline:3px solid rgba(10,132,255,.8)!important;outline-offset:2px}
.stButton button p{font-weight:600}
[data-testid="stSidebar"] .stButton button{background:transparent!important;justify-content:flex-start;min-height:2.3rem;font-weight:500;padding-left:.55rem}
[data-testid="stSidebar"] .stButton button:hover{background:rgba(120,120,128,.2)!important}
[data-testid="stSidebar"] .stButton{margin-bottom:-.6rem}
[data-baseweb="select"]>div{border-radius:9px!important;background:rgba(120,120,128,.24)!important;border:0!important}
/* page */
.toolbar{display:flex;align-items:flex-end;justify-content:space-between;gap:1rem;margin:0 0 1.1rem}
.toolbar .h1{font-size:2.1rem;line-height:1.1;font-weight:700;letter-spacing:-.022em;margin:0;padding:0}
.toolbar p{margin:.3rem 0 0;color:var(--second);font-size:1rem}
.mode{color:var(--second);font-size:.85rem;text-align:right;line-height:1.4}
.panel{background:var(--panel);border-radius:14px;padding:1.05rem 1.2rem 1.15rem;margin-bottom:1.1rem;
box-shadow:0 1px 0 rgba(255,255,255,.04) inset,0 8px 24px -12px rgba(0,0,0,.7)}
.ph{display:flex;align-items:center;justify-content:space-between;gap:.8rem;margin:0 0 .7rem}
.ph .h2{font-size:1.18rem;font-weight:600;letter-spacing:-.01em;margin:0;padding:0;color:var(--label)}
.ph small{color:var(--second);font-size:.85rem}
.state{display:inline-flex;align-items:center;gap:.4rem;font-weight:600;font-size:.92rem}
.state .ic{flex:none}
.capsule{display:inline-flex;align-items:center;gap:.45rem;padding:.32rem .8rem .32rem .6rem;border-radius:999px;
background:rgba(120,120,128,.2);font-weight:600;font-size:.95rem}
.spin{animation:spin 1s linear infinite;transform-origin:center}
@keyframes spin{to{transform:rotate(360deg)}}
.changed{animation:arrive .45s var(--out)}
@keyframes arrive{from{opacity:.2;transform:translateY(4px)}}
/* ring */
.ring{display:block;width:100%;height:auto}
.pulse{stroke-dasharray:3 23;animation:travel var(--p) linear infinite}
@keyframes travel{to{stroke-dashoffset:-26}}
.stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));border-top:1px solid var(--sep);margin-top:.6rem;padding-top:.75rem}
.stats div{padding:0 .9rem;border-left:1px solid var(--sep)}
.stats div:first-child{border-left:0;padding-left:0}
.stats b{display:block;font-size:1.55rem;font-weight:600;letter-spacing:-.02em;font-variant-numeric:tabular-nums}
.stats span{color:var(--second);font-size:.85rem}
/* headline + chart */
.headline{display:flex;align-items:baseline;gap:.7rem;flex-wrap:wrap;margin:-.1rem 0 .4rem}
.headline b{font-size:2.6rem;font-weight:700;letter-spacing:-.03em;font-variant-numeric:tabular-nums;line-height:1}
.headline span{color:var(--second)}
.chart{display:block;width:100%;height:auto}
.chart .pt .tip{opacity:0;transition:opacity .12s ease}
.chart .pt:hover .tip{opacity:1}
/* grouped lists */
.list{margin:0;padding:0;list-style:none}
.list li{display:grid;grid-template-columns:22px minmax(0,1fr) auto;gap:.65rem;align-items:start;padding:.62rem 0;border-top:1px solid var(--sep)}
.list li:first-child{border-top:0}
.list .t{font-size:.95rem;line-height:1.4;overflow-wrap:anywhere}
.list .t small{display:block;color:var(--second);font-size:.82rem;margin-top:.12rem}
.list time{color:var(--third);font-size:.8rem;font-variant-numeric:tabular-nums;white-space:nowrap;padding-top:.1rem}
.list .ic{margin-top:.1rem}
.new{animation:slidein .5s var(--out) both}
@keyframes slidein{from{opacity:0;transform:translateY(-6px)}}
.feed{max-height:520px;overflow-y:auto;margin-right:-.4rem;padding-right:.4rem}
.code{font-family:"SF Mono",ui-monospace,Menlo,Consolas,monospace;font-size:.78rem;color:var(--second)}
.kv{display:grid;grid-template-columns:auto 1fr;gap:0;margin:0}
.kv dt,.kv dd{margin:0;padding:.55rem 0;border-top:1px solid var(--sep);font-size:.95rem}
.kv dt{color:var(--second);padding-right:1rem}
.kv dd{text-align:right;font-variant-numeric:tabular-nums;font-weight:500}
.kv dt:first-of-type,.kv dd:first-of-type{border-top:0}
.big{font-size:1.75rem;font-weight:700;letter-spacing:-.02em;margin:.1rem 0 .3rem}
.quiet{color:var(--second);font-size:.95rem;margin:.2rem 0 0}
.empty{color:var(--second);font-size:.95rem;padding:.4rem 0}
/* table */
.scroll{overflow-x:auto}
.feed:focus-visible,.scroll:focus-visible{outline:3px solid rgba(10,132,255,.8);outline-offset:2px;border-radius:6px}
table.tbl{width:100%;min-width:620px;border-collapse:collapse;font-variant-numeric:tabular-nums}
.tbl th{color:var(--second);font-weight:500;font-size:.82rem;text-align:right;padding:0 .6rem .5rem}
.tbl td{padding:.62rem .6rem;border-top:1px solid var(--sep);text-align:right;font-size:.95rem}
.tbl th:first-child,.tbl td:first-child,.tbl th:nth-child(2),.tbl td:nth-child(2){text-align:left}
.tbl td:first-child{font-weight:600}
.meter{display:inline-block;width:64px;height:6px;border-radius:3px;background:rgba(120,120,128,.3);vertical-align:middle;margin-left:.5rem;overflow:hidden}
.meter i{display:block;height:100%;border-radius:3px}
@media (prefers-reduced-motion: reduce){*,*:before,*:after{animation:none!important;transition:none!important}}
@media (max-width:900px){.stats{grid-template-columns:repeat(2,minmax(0,1fr));row-gap:.8rem}.stats div:nth-child(3){border-left:0;padding-left:0}
.block-container{padding:1rem}}
</style>"""
for _k, _v in {"BG": BG, "PANEL": PANEL, "RAISED": RAISED, "LABEL": LABEL, "SECOND": SECOND, "THIRD": THIRD, "SEP": SEP,
               "BLUE": BLUE, "GREEN": GREEN, "ORANGE": ORANGE, "RED": RED}.items():
    CSS = CSS.replace(f"%({_k})s", _v)


# --- theme choice ---------------------------------------------------------------------------------
LOOKS = {"apple": "Apple (new)", "glass": "Glass", "classic": "Classic"}


def theme_from_env() -> str:
    """NETOPS_THEME=apple|glass|classic. Anything else, or nothing, means apple."""
    v = os.getenv("NETOPS_THEME", "apple").strip().lower()
    return v if v in LOOKS else "apple"


# --- pure helpers ---------------------------------------------------------------------------------
def delivered_pct(snap: dict) -> float:
    return round(max(0.0, 100.0 - max(l["packet_loss_pct"] for l in snap["links"])), 2)


def push_history(hist: list[dict], state: dict, clock: str, limit: int = HISTORY_MAX) -> list[dict]:
    """New list with this tick appended, last `limit` kept. The input is not changed."""
    point = {"t": clock, "v": delivered_pct(state["snapshot"]), "status": state["status"]}
    return (list(hist) + [point])[-max(1, limit):]


def incident_window(hist: list[dict]) -> tuple[int | None, int | None]:
    """(onset, restored) indexes of the latest incident in the history. restored is None while it's still open."""
    onset = None
    for i, p in enumerate(hist):
        bad = p["v"] < 100 or p["status"] in ("ANOMALY", "RESOLVING", "ESCALATED")
        prev_bad = i > 0 and (hist[i - 1]["v"] < 100 or hist[i - 1]["status"] in ("ANOMALY", "RESOLVING", "ESCALATED"))
        if bad and not prev_bad:
            onset = i
    if onset is None:
        return None, None
    for j in range(onset + 1, len(hist)):
        if hist[j]["v"] >= 100 and hist[j]["status"] in ("HEALTHY", "MITIGATED"):
            return onset, j
    return onset, None


def focus_link(snap: dict, t1: dict) -> dict | None:
    """The span to watch: a broken or affected one first, then one the agent is still protecting."""
    links = {l["id"]: l for l in snap["links"]}
    affected = [links[a] for a in t1.get("affected", []) if a in links]
    for pick in ([l for l in affected if l["state"] == "down"], affected,
                 [l for l in snap["links"] if l["state"] != "up"],
                 [l for l in snap["links"] if l["rerouted"] or l["qos_policy"]]):
        if pick:
            return pick[0]
    return None


def flow_delay(now_s: float) -> str:
    """Negative delay keeps the light moving smoothly across the 1 s refresh instead of restarting."""
    return f"-{now_s % FLOW_PERIOD_S:.2f}s"


def _state(word: str, color: str, ic: str, cls: str = "") -> str:
    spin = " spin" if ic == "spinner" else ""
    return f'<span class="state {cls}" style="color:{color}">{icon(ic, color, 17, spin)}{html.escape(word)}</span>'


# --- builders ---------------------------------------------------------------------------------------
def toolbar(mode: dict) -> str:
    ai = "Offline demo, no external AI" if mode["forced_mock"] else f'Tier-1 {mode["tier1"]} · Tier-2 {mode["tier2"]}'
    return ('<div class="toolbar"><div><div class="h1" role="heading" aria-level="1">Autonomous NetOps</div>'
            '<p>Self-healing optical network · 4 towers, 4 fiber spans, one guarded AI agent</p></div>'
            f'<div class="mode">{html.escape(ai)}</div></div>')


def status_capsule(status: str, changed: bool = False) -> str:
    word, color, ic = STATUS[status]
    spin = " spin" if ic == "spinner" else ""
    live = ' role="status"' if changed else ""  # announced once when it changes, not on every 1 s refresh
    return (f'<span class="capsule{" changed" if changed else ""}"{live} style="color:{color}">'
            f'{icon(ic, color, 17, spin)}{html.escape(word)}</span>')


def _span_style(l: dict) -> tuple[str, str, bool]:
    """(colour, word, light flowing?) for one fiber span."""
    idle = l["rerouted"] and l["role"] == "primary"
    if l["state"] == "down":
        return RED, "Cut", False
    if idle:
        return THIRD, "Rerouted", False
    if l["state"] == "degraded":
        return ORANGE, "Degraded", True
    if l["role"] == "backup" and l["utilization_pct"] > 40:
        return BLUE, "Carrying traffic", True
    if l["qos_policy"]:
        return BLUE, "QoS on", True
    return GREEN, "Backup standby" if l["role"] == "backup" else "Healthy", l["utilization_pct"] > 0


def ring_svg(snap: dict, focus: str | None = None, now_s: float = 0.0) -> str:
    towers = {t["id"]: t for t in snap["towers"]}
    spans = "; ".join(f'{l["id"]} {_span_style(l)[1].lower()}' for l in snap["links"])
    p = ['<svg class="ring" viewBox="0 0 640 376" xmlns="http://www.w3.org/2000/svg" role="img" '
         f'aria-label="Fiber ring of towers T1 to T4. {html.escape(spans)}.">']
    for l in snap["links"]:
        (x1, y1), (x2, y2) = POS[l["from"]], POS[l["to"]]
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        color, word, flowing = _span_style(l)
        w = 5 + min(l["utilization_pct"], 120) / 30
        p.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{FIBER}" stroke-width="{w + 4:.1f}" stroke-linecap="round"/>')
        if l["state"] == "down":
            # light reaches the break and stops: two lit halves with a gap
            gx, gy = (x2 - x1) * 0.06, (y2 - y1) * 0.06
            for (ax, ay, bx, by) in ((x1, y1, mx - gx, my - gy), (mx + gx, my + gy, x2, y2)):
                p.append(f'<line x1="{ax}" y1="{ay}" x2="{bx:.1f}" y2="{by:.1f}" stroke="{RED}" stroke-opacity=".55" '
                         f'stroke-width="{w:.1f}" stroke-linecap="round"/>')
            p.append(f'<g transform="translate({mx},{my})"><circle r="15" fill="{PANEL}" stroke="{RED}" stroke-width="2"/>'
                     f'<path d="M-5.5 -5.5L5.5 5.5M5.5 -5.5L-5.5 5.5" stroke="{RED}" stroke-width="2.4" stroke-linecap="round"/></g>')
        else:
            op = ".35" if word == "Rerouted" else ".9"
            p.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-opacity="{op}" '
                     f'stroke-width="{w:.1f}" stroke-linecap="round"/>')
            if flowing:
                speed = max(0.5, FLOW_PERIOD_S * (60 / max(l["utilization_pct"], 15)))
                p.append(f'<line class="pulse" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#fff" stroke-opacity=".85" '
                         f'stroke-width="{max(2.0, w - 3):.1f}" stroke-linecap="round" '
                         f'style="--p:{speed:.2f}s;animation-delay:-{now_s % speed:.2f}s"/>')
        # span label, set beside the line, never on it
        vertical = x1 == x2
        # side spans are labelled inside the ring so the labels never run off the drawing
        lx, ly = (mx + (-34 if mx > 320 else 34), my) if vertical else (mx, my + (-30 if my < 188 else 34))
        anchor = ("end" if mx > 320 else "start") if vertical else "middle"
        ring = f' stroke="{RED}" stroke-width="1.5"' if l["id"] == focus and l["state"] == "down" else ""
        tw = 150
        bx = lx - (0 if anchor == "start" else tw if anchor == "end" else tw / 2)
        p.append(f'<rect x="{bx:.1f}" y="{ly - 20:.1f}" width="{tw}" height="40" rx="9" fill="{RAISED}"{ring}/>'
                 f'<text x="{bx + 12:.1f}" y="{ly - 3:.1f}" font-size="13" font-weight="600" fill="{LABEL}">{html.escape(l["id"])}'
                 f'<tspan fill="{SECOND}" font-weight="400"> · {l["rx_dbm"]:g} dBm</tspan></text>'
                 f'<text x="{bx + 12:.1f}" y="{ly + 13:.1f}" font-size="12.5" font-weight="500" fill="{color}">{word}</text>')
    for tid, (x, y) in POS.items():
        word, c, ic = TOWER_STATE[towers[tid]["status"]]
        p.append(f'<circle cx="{x}" cy="{y}" r="26" fill="{PANEL}" stroke="{c}" stroke-width="3"/>'
                 f'<text x="{x}" y="{y + 5.5}" font-size="16" font-weight="700" text-anchor="middle" fill="{LABEL}">{tid}</text>')
    p.append("</svg>")
    return "".join(p)


def stat_strip(snap: dict, alerts: list[dict]) -> str:
    down = sum(l["state"] == "down" for l in snap["links"])
    rer = sum(bool(l["rerouted"]) for l in snap["links"])
    qos = sum(bool(l["qos_policy"]) for l in snap["links"])
    ok = sum(t["status"] in ("ok", "mitigated") for t in snap["towers"])
    # traffic delivered already has its own headline below, so this strip counts towers instead of repeating it
    items = [(f"{ok} of {len(snap['towers'])}", "towers serving", GREEN if ok == len(snap["towers"]) else ORANGE),
             (str(down), "spans down" if down != 1 else "span down", RED if down else LABEL),
             (str(rer + qos), "fixes active", BLUE if rer + qos else LABEL),
             (str(len(alerts)), "crew alerts" if len(alerts) != 1 else "crew alert", ORANGE if alerts else LABEL)]
    return '<div class="stats">' + "".join(f'<div><b style="color:{c}">{v}</b><span>{k}</span></div>' for v, k, c in items) + "</div>"


def network_panel(snap: dict, alerts: list[dict], status: str, focus: str | None, now_s: float, changed: bool) -> str:
    return (f'<div class="panel"><div class="ph"><div class="h2" role="heading" aria-level="2">Network</div>{status_capsule(status, changed)}</div>'
            f'{ring_svg(snap, focus, now_s)}{stat_strip(snap, alerts)}</div>')


def _smooth(pts: list[tuple[float, float]]) -> str:
    if len(pts) == 1:
        return f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"
    d = [f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"]
    for i in range(len(pts) - 1):
        p0, p1, p2, p3 = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, len(pts) - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d.append(f"C{c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}")
    return "".join(d)


def traffic_panel(hist: list[dict], w: int = 760, h: int = 220) -> str:
    """Headline number with its recent history, the fault's onset and the time to restore marked."""
    if not hist:
        return '<div class="panel"><div class="ph"><div class="h2" role="heading" aria-level="2">Traffic delivered</div></div><p class="empty">Starting…</p></div>'
    now = hist[-1]["v"]
    onset, restored = incident_window(hist)
    if onset is not None and restored is not None:
        note = f"Restored in {restored - onset} s after the fault"
    elif onset is not None:
        note = f"Fault {len(hist) - 1 - onset} s ago, fixing"
    else:
        note = "No loss in the last %d s" % len(hist)
    head = (f'<div class="headline"><b style="color:{GREEN if now >= 100 else RED}">{now:g}%</b>'
            f'<span>{html.escape(note)}</span></div>')
    pl, pr, pt, pb = 44, 12, 14, 26
    lo = min(80.0, math.floor(min(p["v"] for p in hist) / 10) * 10)
    n = len(hist)
    step = (w - pl - pr) / max(HISTORY_MAX - 1, 1)  # fixed time scale: 90 s across, newest at the right
    x0 = w - pr - (n - 1) * step

    def xy(i: int, v: float) -> tuple[float, float]:
        return x0 + i * step, pt + (100 - v) / (100 - lo) * (h - pt - pb)

    pts = [xy(i, p["v"]) for i, p in enumerate(hist)]
    base = h - pb
    line = _smooth(pts)
    s = [f'<svg class="chart" viewBox="0 0 {w} {h}" role="img" aria-label="Traffic delivered over the last {n} seconds, now {now:g} percent. {html.escape(note)}">',
         f'<defs><linearGradient id="af" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{BLUE}" stop-opacity=".32"/>'
         f'<stop offset="1" stop-color="{BLUE}" stop-opacity="0"/></linearGradient></defs>']
    for v in (100, (100 + lo) / 2, lo):
        _, y = xy(0, v)
        s.append(f'<line x1="{pl}" y1="{y:.1f}" x2="{w - pr}" y2="{y:.1f}" stroke="{SEP}"/>'
                 f'<text x="{pl - 8}" y="{y + 4:.1f}" font-size="11.5" text-anchor="end" fill="{THIRD}">{v:g}%</text>')
    if onset is not None:
        xa = pts[onset][0] - step / 2
        xb = pts[restored][0] if restored is not None else pts[-1][0]
        s.append(f'<rect x="{xa:.1f}" y="{pt}" width="{max(xb - xa, 2):.1f}" height="{base - pt}" fill="{RED}" fill-opacity=".1"/>'
                 f'<line x1="{xa:.1f}" y1="{pt}" x2="{xa:.1f}" y2="{base}" stroke="{RED}" stroke-width="1.5"/>'
                 f'<text x="{xa + 6:.1f}" y="{pt + 12}" font-size="11.5" font-weight="600" fill="{RED}">Fault</text>')
        if restored is not None:
            s.append(f'<line x1="{xb:.1f}" y1="{pt}" x2="{xb:.1f}" y2="{base}" stroke="{GREEN}" stroke-width="1.5"/>'
                     f'<text x="{xb + 6:.1f}" y="{pt + 12}" font-size="11.5" font-weight="600" fill="{GREEN}">Restored</text>')
    s.append(f'<path d="{line}L{pts[-1][0]:.1f} {base}L{pts[0][0]:.1f} {base}Z" fill="url(#af)"/>'
             f'<path d="{line}" fill="none" stroke="{BLUE}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>'
             f'<circle cx="{pts[-1][0]:.1f}" cy="{pts[-1][1]:.1f}" r="4.5" fill="{BLUE}" stroke="{PANEL}" stroke-width="2"/>'
             f'<text x="{pl}" y="{h - 6}" font-size="11.5" fill="{THIRD}">90 s ago</text>'
             f'<text x="{w - pr}" y="{h - 6}" font-size="11.5" text-anchor="end" fill="{THIRD}">now</text>')
    for p, (x, y) in zip(hist, pts, strict=True):
        tx = min(max(x - 66, pl), w - pr - 132)
        ty = y - 58 if y > pt + 60 else y + 12
        word, c, _ = STATUS[p["status"]]
        s.append(f'<g class="pt"><rect x="{x - step / 2:.1f}" y="{pt}" width="{step:.1f}" height="{base - pt}" fill="transparent"/>'
                 f'<g class="tip"><line x1="{x:.1f}" y1="{pt}" x2="{x:.1f}" y2="{base}" stroke="{SECOND}" stroke-opacity=".5"/>'
                 f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{BLUE}"/>'
                 f'<rect x="{tx:.1f}" y="{ty:.1f}" width="132" height="46" rx="8" fill="{RAISED}"/>'
                 f'<text x="{tx + 10:.1f}" y="{ty + 19:.1f}" font-size="13" font-weight="600" fill="{LABEL}">{p["v"]:g}% '
                 f'<tspan font-weight="400" fill="{SECOND}">{html.escape(p["t"])}</tspan></text>'
                 f'<text x="{tx + 10:.1f}" y="{ty + 36:.1f}" font-size="11.5" fill="{c}">{html.escape(word)}</text></g></g>')
    s.append("</svg>")
    return f'<div class="panel"><div class="ph"><div class="h2" role="heading" aria-level="2">Traffic delivered</div><small>last 90 s · hover for detail</small></div>{head}{"".join(s)}</div>'


def _action(link: dict) -> str:
    if link["rerouted"]:
        return "Traffic moved to the backup span"
    if link["qos_policy"]:
        return "Bulk traffic throttled to protect calls"
    if link["state"] == "down":
        return "Waiting for the AI agent"
    return "Watching"


def inspector(link: dict | None, t1: dict, status: str, now_clock: str = "") -> str:
    if link is None:
        return ('<div class="panel"><div class="ph"><div class="h2" role="heading" aria-level="2">Incident</div></div>'
                f'{_state("No open incidents", GREEN, "check")}'
                '<p class="quiet">Press a fault button, or keys 1 to 4, and the broken span shows up here.</p></div>')
    color, word, _ = _span_style(link)
    cause = t1.get("suspected_cause") if t1.get("anomaly") else None
    rows = [("State", _state(word, color, "x" if link["state"] == "down" else "warn" if link["state"] == "degraded" else "shield"
                             if (link["rerouted"] or link["qos_policy"]) else "check")),
            ("Likely cause", html.escape(str(cause).replace("_", " ")) if cause else "Handled"),
            ("Receive power", f'{link["rx_dbm"]:g} dBm'), ("Packet loss", f'{link["packet_loss_pct"]:g}%'),
            ("Load", f'{link["utilization_pct"]:.0f}%'), ("Action", html.escape(_action(link)))]
    kv = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in rows)
    return (f'<div class="panel"><div class="ph"><div class="h2" role="heading" aria-level="2">Incident</div><small>{html.escape(STATUS[status][0])}</small></div>'
            f'<div class="big">Span {html.escape(link["id"])}</div><dl class="kv">{kv}</dl></div>')


def _result_text(r: dict) -> tuple[str, str]:
    d = r["details"]
    if r["verified"]:
        word, c = "Verified", GREEN
    elif r["rolled_back"]:
        word, c = "Rolled back", ORANGE
    elif r["ok"]:
        word, c = "Done", GREEN
    else:
        word, c = "Refused by guardrail", ORANGE
    note = d.get("reason") or d.get("note") or (f'loss after fix {d["post_fix_loss_pct"]}%' if "post_fix_loss_pct" in d else "")
    return f'<span style="color:{c};font-weight:600">{word}</span>' + (f'<small>{html.escape(str(note))}</small>' if note else ""), c


def activity(entries: list[dict], running: bool, seen: int = 0) -> str:
    head = ('<div class="panel"><div class="ph"><div class="h2" role="heading" aria-level="2">AI agent</div>'
            + (_state("Working", ORANGE, "spinner") if running else f'<small>{len(entries)} steps</small>') + "</div>")
    if not entries:
        return head + '<p class="empty">Each step the agent takes shows up here: what it noticed, what it decided, and every tool call the guardrails checked.</p></div>'
    total = len(entries)
    rows = []
    for k, e in enumerate(reversed(entries[-80:])):
        step = e["step"]
        ic, c = STEP.get(step, ("doc", SECOND))
        if step == "tool_call":
            body = (f'Called <b>{html.escape(e["name"])}</b>'
                    f'<small class="code">{html.escape(json.dumps(e["args"]))}</small>')
        elif step == "tool_result":
            body, c = _result_text(e["result"])
        else:
            body = html.escape(e.get("text", ""))
        new = ' class="new"' if total - k > seen else ""
        rows.append(f'<li{new}>{icon(ic, c, 18)}<div class="t">{body}</div><time>{html.escape(e["ts"])}</time></li>')
    return head + f'<div class="feed" tabindex="0" role="region" aria-label="AI agent steps, newest first"><ul class="list">{"".join(rows)}</ul></div></div>'


def towers_table(snap: dict) -> str:
    rows = []
    for t in snap["towers"]:
        word, c, ic = TOWER_STATE[t["status"]]
        load = max(0, min(100, t["load_pct"]))
        crc = t["crc_error_rate"]
        rows.append(f'<tr><td>{html.escape(t["id"])}</td><td>{_state(word, c, ic)}</td><td>{t["rx_dbm"]:g} dBm</td>'
                    f'<td>{crc * 100:.2f}%</td><td>{t["packet_loss_pct"]:g}%</td><td>{t["latency_ms"]:g} ms</td>'
                    f'<td>{t["load_pct"]:g}%<span class="meter"><i style="width:{load}%;background:{ORANGE if load > 90 else BLUE}"></i></span></td></tr>')
    return ('<div class="panel"><div class="ph"><div class="h2" role="heading" aria-level="2">Towers</div></div><div class="scroll" tabindex="0" role="region" aria-label="Towers table"><table class="tbl"><thead><tr><th>Tower</th><th>Status</th>'
            '<th>Receive power</th><th>CRC errors</th><th>Loss</th><th>Latency</th><th>Load</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div></div>')


def crew_panel(alerts: list[dict], seen: int = 0) -> str:
    head = '<div class="panel"><div class="ph"><div class="h2" role="heading" aria-level="2">Field crew</div>' + (f'<small>{len(alerts)} sent</small>' if alerts else "") + "</div>"
    if not alerts:
        return head + '<p class="empty">No crew dispatched.</p></div>'
    total = len(alerts)
    rows = []
    for k, a in enumerate(reversed(alerts)):
        crit = a["severity"] == "critical"
        c = RED if crit else BLUE if a["action_needed"] == "qos" else ORANGE
        new = ' class="new"' if total - k > seen else ""
        rows.append(f'<li{new}>{icon("person", c, 18)}<div class="t"><b>{html.escape(a["title"])}</b> · {html.escape(a["span"])}'
                    f'<small>{html.escape(a["crew_instruction"])}</small></div>'
                    f'<time>{"Urgent" if crit else html.escape(a["severity"].capitalize())}</time></li>')
    return head + f'<ul class="list">{"".join(rows)}</ul></div>'
