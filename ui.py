"""Visual design: page styling and small HTML building blocks."""

from __future__ import annotations

import html
import math

BRAND = "#1d4ed8"
NAVY = "#0b1f4b"

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap');

:root{
  --navy:#0b1f4b; --brand:#1d4ed8; --brand-2:#0ea5e9; --ink:#0f172a; --muted:#64748b;
  --line:#e2e8f0; --soft:#f1f5f9; --bg:#f6f8fc; --ok:#16a34a; --warn:#d97706; --err:#dc2626;
  --radius:14px; --shadow:0 1px 2px rgba(15,23,42,.06),0 8px 24px rgba(15,23,42,.06);
}
.stApp{background:var(--bg); font-family:'Inter',system-ui,-apple-system,'Segoe UI',sans-serif;}
.stApp h1,.stApp h2,.stApp h3,.stApp h4{font-family:'Inter',sans-serif; letter-spacing:-.01em;}
header[data-testid="stHeader"]{background:transparent;}
.block-container{padding-top:1.2rem !important; padding-bottom:3rem; max-width:1500px;}
#MainMenu, footer{visibility:hidden;}

/* ---------- Sidebar ---------- */
section[data-testid="stSidebar"][data-collapsed="false"], section[data-testid="stSidebar"][aria-expanded="true"]{width:470px !important; min-width:470px !important;}
section[data-testid="stSidebar"]{background:#ffffff; border-right:1px solid var(--line);}
section[data-testid="stSidebar"] .block-container, section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"]{padding-top:.6rem;}
.side-brand{display:flex; align-items:center; gap:12px; padding:14px 16px; margin:0 0 14px 0;
  border-radius:var(--radius); color:#fff;
  background:linear-gradient(135deg,var(--navy) 0%,var(--brand) 70%,var(--brand-2) 100%);}
.side-brand .t{font-weight:800; font-size:1.05rem; line-height:1.1}
.side-brand .s{font-size:.78rem; opacity:.85}
.side-label{font-size:.72rem; font-weight:700; letter-spacing:.08em; text-transform:uppercase;
  color:var(--muted); margin:14px 2px 6px;}
section[data-testid="stSidebar"] [data-testid="stExpander"] details{
  border:1px solid var(--line); border-radius:12px; background:#fff; box-shadow:0 1px 2px rgba(15,23,42,.04);}
section[data-testid="stSidebar"] [data-testid="stExpander"] summary{font-weight:600;}
section[data-testid="stSidebar"] [data-testid="stExpander"] summary:hover{color:var(--brand);}
.hint{color:var(--muted); font-size:.82rem; line-height:1.45; margin:0 0 .5rem 0;}
.hint b{color:var(--ink)}

/* ---------- Hero ---------- */
.hero{position:relative; overflow:hidden; border-radius:20px; padding:26px 30px; margin-bottom:18px; color:#fff;
  background:
    linear-gradient(rgba(255,255,255,.06) 1px,transparent 1px) 0 0/28px 28px,
    linear-gradient(90deg,rgba(255,255,255,.06) 1px,transparent 1px) 0 0/28px 28px,
    linear-gradient(120deg,#0b1f4b 0%,#1d4ed8 58%,#0ea5e9 100%);
  box-shadow:0 10px 30px rgba(29,78,216,.25);}
.hero:after{content:""; position:absolute; right:-80px; top:-80px; width:300px; height:300px; border-radius:50%;
  border:2px dashed rgba(255,255,255,.18);}
.hero-row{display:flex; justify-content:space-between; align-items:center; gap:20px; flex-wrap:wrap; position:relative; z-index:1}
.hero-left{display:flex; align-items:center; gap:18px}
.hero-logo{width:58px; height:58px; border-radius:16px; background:rgba(255,255,255,.14);
  display:flex; align-items:center; justify-content:center; border:1px solid rgba(255,255,255,.25)}
.hero .eyebrow{font-size:.72rem; letter-spacing:.16em; font-weight:700; opacity:.8}
.hero h1{margin:2px 0 2px; padding:0; font-size:2rem; font-weight:800; color:#fff}
.hero p{margin:0; opacity:.85; font-size:.95rem}
.chips{display:flex; gap:8px; flex-wrap:wrap}
.chip{background:rgba(255,255,255,.14); border:1px solid rgba(255,255,255,.25); padding:7px 12px;
  border-radius:999px; font-size:.83rem; font-weight:500; white-space:nowrap}

/* ---------- KPI cards ---------- */
.kpis{display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); gap:14px; margin-bottom:18px}
@media (max-width:1100px){.kpis{grid-template-columns:repeat(2,minmax(0,1fr))}}
.kpi{background:#fff; border:1px solid var(--line); border-radius:var(--radius); padding:16px 18px;
  box-shadow:var(--shadow); display:flex; gap:14px; align-items:center}
.kpi .ic{width:44px; height:44px; border-radius:12px; display:flex; align-items:center; justify-content:center; font-size:1.25rem; flex:none}
.kpi .v{font-size:1.35rem; white-space:nowrap; font-weight:800; color:var(--ink); line-height:1.1}
.kpi .l{font-size:.78rem; color:var(--muted); font-weight:500}
.kpi .sub{font-size:.75rem; color:var(--muted)}

/* ---------- Tabs ---------- */
.stTabs [data-baseweb="tab-list"]{gap:6px; background:#fff; padding:6px; border-radius:14px;
  border:1px solid var(--line); box-shadow:var(--shadow); flex-wrap:wrap}
.stTabs [data-baseweb="tab"]{height:40px; padding:0 16px; border-radius:10px; background:transparent;
  font-weight:600; color:#334155}
.stTabs [data-baseweb="tab"] p{font-weight:600; font-size:.9rem}
.stTabs [data-baseweb="tab"]:hover{background:var(--soft); color:var(--brand)}
.stTabs [aria-selected="true"]{background:linear-gradient(135deg,var(--brand),var(--brand-2)) !important; color:#fff !important;
  box-shadow:0 4px 12px rgba(29,78,216,.3)}
.stTabs [aria-selected="true"] p{color:#fff !important}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"]{display:none}
.stTabs [data-baseweb="tab-panel"]{padding-top:16px}

/* ---------- Section cards ---------- */
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"] .card-marker){
  background:#fff; border-radius:var(--radius); box-shadow:var(--shadow); border-color:var(--line) !important}
.sec{display:flex; align-items:center; justify-content:space-between; gap:12px; margin:2px 0 12px}
.sec .t{font-weight:700; font-size:1.05rem; color:var(--ink); display:flex; align-items:center; gap:10px}
.sec .t .b{width:30px; height:30px; border-radius:9px; display:inline-flex; align-items:center; justify-content:center;
  background:#eff6ff; color:var(--brand); font-size:.95rem}
.sec .d{font-size:.82rem; color:var(--muted)}

/* ---------- Tables ---------- */
.tbl-wrap{border:1px solid var(--line); border-radius:12px; overflow:auto; background:#fff}
table.tbl{border-collapse:separate; border-spacing:0; width:100%; font-size:.85rem}
table.tbl thead th{position:sticky; top:0; z-index:1; background:linear-gradient(180deg,#f8fafc,#eef2f7);
  color:#334155; font-weight:700; text-align:left; padding:10px 12px; border-bottom:1px solid var(--line);
  white-space:nowrap; font-size:.76rem; letter-spacing:.03em; text-transform:uppercase}
table.tbl td{padding:8px 12px; border-bottom:1px solid #f1f5f9; color:var(--ink); white-space:nowrap}
table.tbl tbody tr:nth-child(even) td{background:#fbfcfe}
table.tbl tbody tr:hover td{background:#eff6ff}
table.tbl td.num{font-family:'JetBrains Mono',ui-monospace,monospace; text-align:right; font-size:.82rem}
table.tbl th.num{text-align:right}
table.tbl td.neg{color:#b91c1c}
table.tbl td.name{font-weight:700}
table.tbl tr.group td{background:#eef4ff !important; color:var(--brand); font-weight:700; font-size:.78rem;
  letter-spacing:.05em; text-transform:uppercase}
.pill{display:inline-block; padding:2px 9px; border-radius:999px; font-size:.72rem; font-weight:700}
.pill.ok{background:#dcfce7; color:#166534} .pill.err{background:#fee2e2; color:#991b1b}
.pill.warn{background:#fef3c7; color:#92400e} .pill.info{background:#e0f2fe; color:#075985}
.pill.st{background:#eef2ff; color:#3730a3}

/* ---------- Shape cards ---------- */
.shapes{display:grid; grid-template-columns:repeat(auto-fill,minmax(300px,1fr)); gap:16px}
.shape{background:#fff; border:1px solid var(--line); border-radius:var(--radius); overflow:hidden; box-shadow:var(--shadow)}
.shape .pv{background:
    linear-gradient(#eef2f7 1px,transparent 1px) 0 0/20px 20px,
    linear-gradient(90deg,#eef2f7 1px,transparent 1px) 0 0/20px 20px, #fbfcfe;
  border-bottom:1px solid var(--line); display:flex; justify-content:center; padding:10px}
.shape .bd{padding:14px 16px}
.shape .nm{font-weight:700; font-size:1rem; display:flex; justify-content:space-between; align-items:center; gap:8px}
.shape .big{font-size:1.5rem; font-weight:800; margin:8px 0 2px}
.shape .km{font-size:.95rem; font-weight:600; color:var(--brand)}
.shape .grid{display:grid; grid-template-columns:1fr 1fr; gap:6px 14px; margin-top:12px; font-size:.82rem}
.shape .grid span{color:var(--muted)} .shape .grid b{font-family:'JetBrains Mono',monospace; font-weight:500}

/* ---------- Misc ---------- */
.stButton>button, .stDownloadButton>button, .stFormSubmitButton>button{border-radius:10px; font-weight:600; border:1px solid var(--line)}
.stDownloadButton>button{height:48px; justify-content:flex-start; background:#fff}
.stDownloadButton>button:hover, .stButton>button:hover{border-color:var(--brand); color:var(--brand)}
.stFormSubmitButton>button{background:linear-gradient(135deg,var(--brand),var(--brand-2)); color:#fff; border:none}
.stFormSubmitButton>button:hover{color:#fff; filter:brightness(1.05)}
[data-testid="stPlotlyChart"]{background:#fff; border-radius:var(--radius)}
.empty{text-align:center; padding:40px 20px; color:var(--muted); background:#fff; border:1px dashed #cbd5e1; border-radius:var(--radius)}
.empty .e{font-size:2.2rem}
.issue{display:flex; gap:12px; align-items:flex-start; padding:12px 14px; border-radius:12px; margin-bottom:8px; border:1px solid}
.issue.error{background:#fef2f2; border-color:#fecaca} .issue.warning{background:#fffbeb; border-color:#fde68a}
.issue.info{background:#f0f9ff; border-color:#bae6fd}
.issue .w{font-weight:700} .issue .m{color:#334155; font-size:.88rem}
.foot{margin-top:28px; text-align:center; color:var(--muted); font-size:.8rem}
.metric-row{display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:12px; margin-bottom:14px}
.metric{background:#fff; border:1px solid var(--line); border-radius:12px; padding:12px 14px}
.metric .l{font-size:.75rem; color:var(--muted); font-weight:600; text-transform:uppercase; letter-spacing:.05em}
.metric .v{font-size:1.25rem; font-weight:800; margin-top:4px; font-family:'JetBrains Mono',monospace}
</style>
"""

LOGO_SVG = """<svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="1.6"
 stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="6" r="3"/><path d="M12 9v3"/>
<path d="M12 12 5 21M12 12l7 9M12 12v9"/><path d="M9 6h-4M19 6h-4"/></svg>"""

esc = html.escape


def hero(project: str, subtitle_chips: list[str]) -> str:
    chips = "".join(f'<span class="chip">{esc(c)}</span>' for c in subtitle_chips)
    return f"""
<div class="hero"><div class="hero-row">
  <div class="hero-left">
    <div class="hero-logo">{LOGO_SVG}</div>
    <div><div class="eyebrow">LAND SURVEY TOOLKIT</div>
      <h1>Survey Calculator</h1>
      <p>{esc(project)}</p></div>
  </div>
  <div class="chips">{chips}</div>
</div></div>"""


def side_brand() -> str:
    return f"""<div class="side-brand"><div class="hero-logo" style="width:42px;height:42px;border-radius:12px">
{LOGO_SVG.replace('34', '24')}</div><div><div class="t">Data entry</div>
<div class="s">Fill the sections in order · results update live</div></div></div>"""


def side_label(text: str) -> str:
    return f'<div class="side-label">{esc(text)}</div>'


def hint(text_html: str) -> str:
    return f'<div class="hint">{text_html}</div>'


def kpis(items: list[tuple[str, str, str, str, str]]) -> str:
    """items: (icon, value, label, sub, colour)"""
    cards = []
    for icon, value, label, sub, color in items:
        cards.append(f"""<div class="kpi"><div class="ic" style="background:{color}1a;color:{color}">{icon}</div>
<div><div class="v">{esc(value)}</div><div class="l">{esc(label)}</div>
{f'<div class="sub">{esc(sub)}</div>' if sub else ''}</div></div>""")
    return f'<div class="kpis">{"".join(cards)}</div>'


def section(icon: str, title: str, desc: str = "") -> str:
    return (f'<div class="sec"><div class="t"><span class="b">{icon}</span>{esc(title)}</div>'
            f'<div class="d">{esc(desc)}</div></div>')


def metrics(items: list[tuple[str, str]]) -> str:
    return '<div class="metric-row">' + "".join(
        f'<div class="metric"><div class="l">{esc(l)}</div><div class="v">{esc(v)}</div></div>' for l, v in items
    ) + "</div>"


def empty(icon: str, text: str) -> str:
    return f'<div class="empty"><div class="e">{icon}</div><div>{esc(text)}</div></div>'


def issue(level: str, where: str, message: str) -> str:
    icon = {"error": "⛔", "warning": "⚠️"}.get(level, "ℹ️")
    return (f'<div class="issue {level}"><div>{icon}</div><div><div class="w">{esc(where)}</div>'
            f'<div class="m">{esc(message)}</div></div></div>')


def pill(text: str, kind: str) -> str:
    return f'<span class="pill {kind}">{esc(text)}</span>'


def table(columns: list[tuple[str, str]], rows: list[dict], max_height: int = 520,
          groups: list[tuple[int, str]] | None = None) -> str:
    """Styled HTML table.

    columns: (key, label); a label ending in '#' marks a numeric column
    (right-aligned, monospaced, negatives tinted). Values starting with '<span'
    are trusted HTML (pills); everything else is escaped.
    groups: (row index, caption) to insert group header rows.
    """
    heads, kinds = [], []
    for key, label in columns:
        num = label.endswith("#")
        kinds.append((key, num))
        heads.append(f'<th class="{"num" if num else ""}">{esc(label.rstrip("#"))}</th>')
    group_at = dict(groups or [])
    body = []
    for i, r in enumerate(rows):
        if i in group_at:
            body.append(f'<tr class="group"><td colspan="{len(columns)}">{esc(group_at[i])}</td></tr>')
        cells = []
        for j, (key, num) in enumerate(kinds):
            v = r.get(key, "")
            v = "" if v is None else str(v)
            if v.startswith("<span"):
                cells.append(f"<td>{v}</td>")
            elif num:
                cls = "num neg" if v.startswith("-") else "num"
                cells.append(f'<td class="{cls}">{esc(v)}</td>')
            else:
                cells.append(f'<td class="{"name" if j == 0 or key in ("Point", "name") else ""}">{esc(v)}</td>')
        body.append("<tr>" + "".join(cells) + "</tr>")
    return (f'<div class="tbl-wrap" style="max-height:{max_height}px"><table class="tbl"><thead><tr>'
            + "".join(heads) + "</tr></thead><tbody>" + "".join(body) + "</tbody></table></div>")


def shape_svg(es: list[float], ns: list[float], closed: bool, color: str, w: int = 280, h: int = 150) -> str:
    if len(es) < 2:
        return ""
    minx, maxx, miny, maxy = min(es), max(es), min(ns), max(ns)
    span = max(maxx - minx, maxy - miny, 1e-9)
    pad = 14
    s = min((w - 2 * pad) / max(maxx - minx, 1e-9), (h - 2 * pad) / max(maxy - miny, 1e-9))
    s = min(s, (min(w, h) - 2 * pad) / span * 4)
    ox = (w - (maxx - minx) * s) / 2
    oy = (h - (maxy - miny) * s) / 2
    pts = [((e - minx) * s + ox, h - ((n - miny) * s + oy)) for e, n in zip(es, ns)]
    d = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    tag = "polygon" if closed and len(pts) > 2 else "polyline"
    fill = f'fill="{color}" fill-opacity="0.15"' if tag == "polygon" else 'fill="none"'
    dots = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="#fff" stroke="{color}" stroke-width="1.6"/>'
                   for x, y in pts)
    return (f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}"><{tag} points="{d}" {fill} '
            f'stroke="{color}" stroke-width="2.2" stroke-linejoin="round"/>{dots}</svg>')


def shape_card(s: dict, kanal_marla: str) -> str:
    u = s["area_units"]
    kind = pill("Parcel" if s["closed"] else "Line", "st")
    if u:
        big = f'{u["m2"]:,.2f} m²'
        km = f'{kanal_marla} · {u["sqft"]:,.0f} ft²'
        extra = (f'<span>Marla</span><b>{u["marla"]:.3f}</b><span>Acre</span><b>{u["acre"]:.4f}</b>'
                 f'<span>Hectare</span><b>{u["hectare"]:.4f}</b>')
    else:
        big = f'{s["perimeter"]:,.2f} m'
        km = "Total length"
        extra = ""
    return f"""<div class="shape"><div class="pv">{shape_svg(s['e'], s['n'], s['closed'], s['color'])}</div>
<div class="bd"><div class="nm">{esc(s['name'])}{kind}</div>
<div class="big">{big}</div><div class="km">{esc(km)}</div>
<div class="grid"><span>Points</span><b>{len(s['points'])}</b><span>Perimeter</span><b>{s['perimeter']:.3f} m</b>{extra}</div>
</div></div>"""
