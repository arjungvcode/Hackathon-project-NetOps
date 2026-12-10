"""Track 4 — pure HTML/SVG builders for the NOC dashboard (no Streamlit imports => unit-testable).

All model/LLM-originated text is HTML-escaped. No external assets: works offline.
"""
from __future__ import annotations

import html
import json
import math

GREEN, AMBER, RED, BLUE, GREY = "#22c55e", "#f59e0b", "#ef4444", "#38bdf8", "#475569"
STATUS_COLOR = {"ok": GREEN, "mitigated": BLUE, "warn": AMBER, "critical": RED}
LINK_COLOR = {"up": GREEN, "degraded": AMBER, "down": RED}
BANNER = {"HEALTHY": (GREEN, "All systems nominal"), "ANOMALY": (RED, "Anomaly detected — Tier-1 triggered"),
          "RESOLVING": (AMBER, "AI agent resolving…"), "MITIGATED": (BLUE, "Traffic restored — crew dispatched"),
          "ESCALATED": (RED, "Automation cannot fix this — field crew required")}
POS = {"T1": (95, 75), "T2": (405, 75), "T3": (405, 245), "T4": (95, 245)}
STEP_ICON = {"incident": "🚨", "reasoning": "🧠", "tool_call": "🔧", "tool_result": "↳", "rca": "📋"}

CSS = """<style>
.block-container{padding-top:1rem;max-width:1500px}
.noc-h{display:flex;gap:.6rem;align-items:center;flex-wrap:wrap;margin:.2rem 0 .8rem}
.badge{padding:.4rem 1rem;border-radius:999px;color:#06101f;font-weight:800;letter-spacing:.06em}
.badge.pulse{animation:pulse 1.2s ease-in-out infinite}
@keyframes pulse{50%{opacity:.55}}
.chip{display:inline-block;padding:.12rem .55rem;border-radius:6px;font-size:.72rem;font-weight:700;background:#1e293b;color:#cbd5e1;border:1px solid #334155}
.kpis{display:grid;grid-template-columns:repeat(5,1fr);gap:.6rem;margin-bottom:.8rem}
.kpi{background:#111a2e;border:1px solid #1e2b45;border-radius:10px;padding:.5rem .8rem}
.kpi small{color:#7f93b2;text-transform:uppercase;font-size:.65rem;letter-spacing:.08em}
.kpi b{display:block;font-size:1.35rem;font-variant-numeric:tabular-nums}
.panel{background:#0f1830;border:1px solid #1e2b45;border-radius:12px;padding:.6rem .8rem}
.towers{display:grid;grid-template-columns:repeat(4,1fr);gap:.6rem;margin-top:.6rem}
.tc{background:#111a2e;border:1px solid #1e2b45;border-top:3px solid var(--c);border-radius:10px;padding:.5rem .6rem}
.tc-h{display:flex;justify-content:space-between;align-items:center}
.tc .chip{color:var(--c);border-color:var(--c)}
.gauges{display:flex;justify-content:space-around}
.tc-s{display:grid;grid-template-columns:repeat(3,1fr);gap:.2rem;font-size:.68rem;color:#7f93b2;text-align:center;margin-top:.15rem}.tc-s b{display:block;color:#e5edf7;font-size:.85rem}
.bar{height:5px;background:#1e293b;border-radius:3px;margin-top:.35rem;overflow:hidden}.bar i{display:block;height:100%}
.flow{stroke-dasharray:7 9;animation:dash 1s linear infinite}
@keyframes dash{to{stroke-dashoffset:-16}}
.feed{max-height:560px;overflow-y:auto;padding-right:.3rem}
.ev{padding:.35rem .5rem;border-left:3px solid #334155;margin-bottom:.35rem;background:#0f1830;border-radius:0 8px 8px 0;font-size:.84rem;color:#dbe5f4}
.ev.incident{border-color:#ef4444}.ev.reasoning{border-color:#38bdf8}.ev.tool_call{border-color:#a78bfa}
.ev.tool_result{border-color:#22c55e;margin-left:1rem}.ev.tool_result.bad{border-color:#f59e0b}.ev.rca{border-color:#22d3ee;background:#0c2433}
.mono{font-family:ui-monospace,Menlo,monospace;font-size:.74rem;color:#8fa3c2}.ts{color:#5b7090}
.fn{color:#c4b5fd;font-weight:700}
.alert{background:#1a1424;border:1px solid #3b2a4d;border-left:6px solid #f59e0b;border-radius:10px;padding:.6rem .8rem;margin-bottom:.6rem;animation:slide .35s ease-out}
.alert.critical{border-left-color:#ef4444;background:#1f1218}.alert.info{border-left-color:#38bdf8;background:#0f1d2e}
.alert h4{margin:0 0 .25rem;font-size:.95rem}.alert .crew{margin-top:.3rem;color:#fde68a}.alert small{color:#7f93b2}
@keyframes slide{from{opacity:0;transform:translateY(-6px)}}
.empty{color:#7f93b2;border:1px dashed #334155;border-radius:10px;padding:1rem;text-align:center}
</style>"""


def _polar(f: float, r: float = 44, cx: float = 60, cy: float = 58) -> tuple[float, float]:
    th = math.pi * (1 - f)
    return round(cx + r * math.cos(th), 2), round(cy - r * math.sin(th), 2)


def _arc(f0: float, f1: float, color: str, w: int = 9) -> str:
    if f1 - f0 < 0.004:
        return ""
    (x0, y0), (x1, y1) = _polar(f0), _polar(f1)
    return f'<path d="M{x0} {y0} A44 44 0 0 1 {x1} {y1}" stroke="{color}" stroke-width="{w}" fill="none" stroke-linecap="round"/>'


def _gauge(f: float, color: str, value: str, label: str) -> str:
    f = max(0.0, min(1.0, f))
    nx, ny = _polar(f, r=34)
    return (f'<svg viewBox="0 0 120 84" width="100%" style="max-width:130px" role="img" aria-label="{label} {value}">'
            f'{_arc(0, 1, "#1e293b")}{_arc(0, f, color)}'
            f'<line x1="60" y1="58" x2="{nx}" y2="{ny}" stroke="#e5edf7" stroke-width="2.5" stroke-linecap="round"/>'
            f'<circle cx="60" cy="58" r="4" fill="#e5edf7"/>'
            f'<text x="60" y="76" font-size="15" font-weight="700" text-anchor="middle" fill="{color}">{value}</text>'
            f'<text x="60" y="11" font-size="11" text-anchor="middle" fill="#7f93b2">{label}</text></svg>')


def rx_gauge(rx_dbm: float) -> str:
    color = GREEN if rx_dbm > -12 else AMBER if rx_dbm > -25 else RED
    return _gauge((rx_dbm + 45) / 45, color, f"{rx_dbm:g} dBm", "Rx POWER")


def crc_gauge(crc: float) -> str:
    f = (math.log10(max(crc, 1e-4)) + 4) / 4
    color = GREEN if crc < 0.001 else AMBER if crc < 0.02 else RED
    return _gauge(f, color, f"{crc * 100:.2f}%" if crc < 1 else "100%", "CRC ERRORS")


def tower_card(t: dict) -> str:
    c = STATUS_COLOR[t["status"]]
    load = max(0, min(100, t["load_pct"]))
    return (f'<div class="tc" style="--c:{c}"><div class="tc-h"><b>{html.escape(t["id"])}</b>'
            f'<span class="chip">{t["status"].upper()}</span></div>'
            f'<div class="gauges">{rx_gauge(t["rx_dbm"])}{crc_gauge(t["crc_error_rate"])}</div>'
            f'<div class="tc-s"><span>Loss<b>{t["packet_loss_pct"]}%</b></span><span>Latency<b>{t["latency_ms"]} ms</b></span>'
            f'<span>Tx dBm<b>{t["tx_dbm"]:g}</b></span></div>'
            f'<div class="bar"><i style="width:{load}%;background:{AMBER if load > 90 else c}"></i></div>'
            f'<div class="tc-s" style="grid-template-columns:1fr"><span>Load {t["load_pct"]}%</span></div></div>')


def tower_grid(snap: dict) -> str:
    return '<div class="towers">' + "".join(tower_card(t) for t in snap["towers"]) + "</div>"


def topology_svg(snap: dict) -> str:
    towers = {t["id"]: t for t in snap["towers"]}
    p = ['<svg viewBox="0 0 500 320" xmlns="http://www.w3.org/2000/svg" style="width:100%;max-height:340px" role="img" aria-label="Network topology">']
    for l in snap["links"]:
        (x1, y1), (x2, y2) = POS[l["from"]], POS[l["to"]]
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        idle = l["rerouted"] and l["role"] == "primary"
        color = GREY if idle else (BLUE if l["role"] == "backup" and l["utilization_pct"] > 40 else LINK_COLOR[l["state"]])
        cls = "flow" if (l["state"] != "down" and not idle and l["utilization_pct"] > 0) else ""
        dash = ' stroke-dasharray="3 7"' if (l["state"] == "down" or idle) else ""
        w = 3 + min(l["utilization_pct"], 100) / 25
        p.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{w:.1f}" class="{cls}"{dash} opacity="{0.55 if idle else 1}"/>')
        tag = "✕ CUT" if l["state"] == "down" else "↷ REROUTED" if idle else f'{l["utilization_pct"]:.0f}%'
        p.append(f'<rect x="{mx-58}" y="{my-18}" width="116" height="36" rx="7" fill="#0b1220" stroke="{color}"/>'
                 f'<text x="{mx}" y="{my-4}" font-size="10" text-anchor="middle" fill="#9fb3d1">{l["id"]}{" · backup" if l["role"] == "backup" else ""}</text>'
                 f'<text x="{mx}" y="{my+11}" font-size="11" font-weight="700" text-anchor="middle" fill="{color}">{l["rx_dbm"]:g} dBm · {tag}</text>')
    for tid, (x, y) in POS.items():
        c = STATUS_COLOR[towers[tid]["status"]]
        p.append(f'<circle cx="{x}" cy="{y}" r="30" fill="{c}" opacity=".18"/><circle cx="{x}" cy="{y}" r="22" fill="#0b1220" stroke="{c}" stroke-width="3"/>'
                 f'<text x="{x}" y="{y+5}" font-size="14" font-weight="800" text-anchor="middle" fill="{c}">{tid}</text>')
    p.append("</svg>")
    return "".join(p)


def banner(status: str, scenario: str, mode: dict) -> str:
    color, msg = BANNER[status]
    pulse = " pulse" if status in ("RESOLVING", "ANOMALY") else ""
    ai = f'Tier-1 {mode["tier1"]} · Tier-2 {mode["tier2"]}' + (" · OFFLINE DEMO MODE" if mode["forced_mock"] else "")
    return (f'<div class="noc-h"><span class="badge{pulse}" style="background:{color}">{status}</span>'
            f'<span>{html.escape(msg)}</span><span class="chip">scenario: {html.escape(scenario)}</span>'
            f'<span class="chip">{html.escape(ai)}</span></div>')


def kpi_strip(snap: dict, alerts: list[dict]) -> str:
    worst = max(l["packet_loss_pct"] for l in snap["links"])
    down = sum(l["state"] == "down" for l in snap["links"])
    rer = sum(bool(l["rerouted"]) for l in snap["links"])
    qos = sum(bool(l["qos_policy"]) for l in snap["links"])
    items = [("Worst link loss", f"{worst:g}%", RED if worst >= 1 else GREEN), ("Spans down", str(down), RED if down else GREEN),
             ("Active reroutes", str(rer), BLUE if rer else "#e5edf7"), ("QoS policies", str(qos), BLUE if qos else "#e5edf7"),
             ("Field alerts", str(len(alerts)), AMBER if alerts else "#e5edf7")]
    return '<div class="kpis">' + "".join(f'<div class="kpi"><small>{k}</small><b style="color:{c}">{v}</b></div>' for k, v, c in items) + "</div>"


def _result_line(e: dict) -> str:
    r = e["result"]
    d = r["details"]
    tag = "VERIFIED" if r["verified"] else "ROLLED BACK" if r["rolled_back"] else "OK" if r["ok"] else "REFUSED"
    note = d.get("reason") or d.get("note") or (f'post-fix loss {d["post_fix_loss_pct"]}%' if "post_fix_loss_pct" in d else "")
    return f'↳ <b>{tag}</b> <span class="mono">{html.escape(str(note))}</span>'


def feed(entries: list[dict], running: bool) -> str:
    if not entries:
        return ('<div class="empty">Waiting for an incident.<br>Press a fault button (or keys 1–4) — Tier-1 detection, '
                'Tier-2 reasoning and every guarded tool call stream here live.</div>')
    out = []
    for e in reversed(entries[-80:]):
        step, ts = e["step"], f'<span class="ts mono">{html.escape(e["ts"])}</span>'
        bad = ""
        if step == "tool_call":
            body = f'🔧 <span class="fn">{html.escape(e["name"])}</span> <span class="mono">{html.escape(json.dumps(e["args"]))}</span>'
        elif step == "tool_result":
            body = _result_line(e)
            bad = "" if e["result"]["verified"] or e["result"]["ok"] else " bad"
        else:
            body = f'{STEP_ICON.get(step, "•")} {html.escape(e.get("text", ""))}'
        out.append(f'<div class="ev {step}{bad}">{ts} {body}</div>')
    head = '<div class="mono" style="margin-bottom:.4rem">⏳ agent working…</div>' if running else ""
    return f'{head}<div class="feed">{"".join(out)}</div>'


def alerts_html(alerts: list[dict]) -> str:
    if not alerts:
        return '<div class="empty">No field alerts dispatched.</div>'
    out = []
    for a in reversed(alerts):
        kind = "critical" if a["severity"] == "critical" else "info" if a["action_needed"] == "qos" else ""
        out.append(f'<div class="alert {kind}"><h4>{html.escape(a["title"])} — {html.escape(a["span"])}</h4>'
                   f'<div>{html.escape(a["summary"])}</div><div class="crew"><b>Crew:</b> {html.escape(a["crew_instruction"])}</div>'
                   f'<small>{html.escape(a["ts"])} · {a["severity"].upper()}</small></div>')
    return "".join(out)


SHORTCUT_JS = """<script>
const w = window.parent; if (!w.__nocKeys) { w.__nocKeys = true;
  const map = {'1':'Snap Fiber','2':'Bend Cable','3':'Flood Traffic','4':'Saturate Backup','r':'Reset'};
  w.document.addEventListener('keydown', e => {
    if (e.metaKey || e.ctrlKey || e.altKey || ['INPUT','TEXTAREA','SELECT'].includes(e.target.tagName)) return;
    const label = map[e.key.toLowerCase()]; if (!label) return;
    const b = [...w.document.querySelectorAll('button')].find(x => x.innerText.includes(label)); if (b) b.click();
  }); }
</script>"""
