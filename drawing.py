"""Plan drawing (Plotly)."""

from __future__ import annotations

import re

import plotly.graph_objects as go

import surveycalc as sc

PALETTE = ["#2563eb", "#e11d48", "#059669", "#7c3aed", "#ea580c", "#0891b2",
           "#ca8a04", "#db2777", "#4f46e5", "#65a30d"]
FONT = "Inter, Segoe UI, sans-serif"


def alpha(color: str, a: float) -> str:
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", (color or "").strip())
    if not m:
        return f"rgba(37,99,235,{a})"
    h = m.group(1)
    return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{a})"


def make_figure(R: dict, show_labels=True, show_rays=False, show_sides=True, color_by="Station",
                highlight=None, height=720, show_areas=True) -> go.Figure:
    fig = go.Figure()
    pts = R["points"]
    station_names = {s.station for s in R["setups"] if s.e is not None}

    # Shapes underneath everything
    for s in R["shapes"]:
        if len(s["e"]) < 2:
            continue
        closed = s["closed"] and len(s["e"]) > 2
        xs = s["e"] + ([s["e"][0]] if closed else [])
        ys = s["n"] + ([s["n"][0]] if closed else [])
        label = s["name"]
        if s["area"] is not None:
            label += f"  ·  {s['area']:,.2f} m²"
        fig.add_trace(go.Scatter(
            x=xs, y=ys, mode="lines", name=label, legendgroup="shapes",
            legendgrouptitle_text="Shapes" if s is R["shapes"][0] else None,
            line=dict(color=s["color"], width=3), fill="toself" if closed else None,
            fillcolor=alpha(s["color"], 0.13) if closed else None,
            hovertemplate=f"<b>{s['name']}</b><br>Perimeter {s['perimeter']:.3f} m"
                          + (f"<br>Area {s['area']:,.3f} m²" if s["area"] is not None else "")
                          + "<extra></extra>"))
        if show_sides:
            for side in s["sides"]:
                a, b = pts[side["from"]], pts[side["to"]]
                fig.add_annotation(x=(a.e + b.e) / 2, y=(a.n + b.n) / 2, text=f"{side['distance']:.2f} m",
                                   showarrow=False, font=dict(size=10, color=s["color"], family=FONT),
                                   bgcolor="rgba(255,255,255,0.9)", bordercolor=alpha(s["color"], 0.4),
                                   borderwidth=1, borderpad=2)
        if show_areas and s["area"] is not None:
            cx, cy = sum(s["e"]) / len(s["e"]), sum(s["n"]) / len(s["n"])
            u = s["area_units"]
            fig.add_annotation(x=cx, y=cy, showarrow=False,
                               text=f"<b>{s['name']}</b><br>{u['m2']:,.2f} m²<br>{sc.kanal_marla_text(u['marla'])}",
                               font=dict(size=11, color="#0f172a", family=FONT), align="center",
                               bgcolor="rgba(255,255,255,0.85)", bordercolor=s["color"], borderwidth=1.5,
                               borderpad=5)

    # Rays
    if show_rays:
        xs, ys = [], []
        for r in R["observations"]:
            if r.e is not None and r.station in pts:
                sp = pts[r.station]
                xs += [sp.e, r.e, None]
                ys += [sp.n, r.n, None]
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", name="Rays", hoverinfo="skip",
                                 line=dict(color="rgba(100,116,139,0.35)", width=1, dash="dot")))

    # Detail points grouped by station or code
    groups: dict[str, list[sc.Point]] = {}
    for p in pts.values():
        if p.name in station_names or p.source == "control":
            continue
        key = (p.source if color_by == "Station" else (p.code or "No code"))
        groups.setdefault(key, []).append(p)
    for i, (key, plist) in enumerate(sorted(groups.items())):
        color = PALETTE[i % len(PALETTE)]
        fig.add_trace(go.Scatter(
            x=[p.e for p in plist], y=[p.n for p in plist],
            mode="markers+text" if show_labels else "markers",
            text=[p.name for p in plist], textposition="top right",
            textfont=dict(size=10, color="#334155", family=FONT),
            marker=dict(size=9, color=color, line=dict(width=1.5, color="white")),
            name=f"Station {key}" if color_by == "Station" else key,
            legendgroup="points", legendgrouptitle_text="Points" if i == 0 else None,
            customdata=[[p.code or "—", p.source] for p in plist],
            hovertemplate="<b>%{text}</b><br>E  %{x:.3f}<br>N  %{y:.3f}<br>%{customdata[0]}"
                          " · from %{customdata[1]}<extra></extra>"))

    # Stations and control points
    ctrl = [p for p in pts.values() if p.name in station_names or p.source == "control"]
    if ctrl:
        fig.add_trace(go.Scatter(
            x=[p.e for p in ctrl], y=[p.n for p in ctrl], mode="markers+text",
            text=[f"<b>{p.name}</b>" for p in ctrl], textposition="bottom center",
            textfont=dict(size=13, color="#0b1f4b", family=FONT),
            marker=dict(symbol="triangle-up", size=17, color="#0b1f4b", line=dict(width=2, color="#fbbf24")),
            name="Stations / control", legendgroup="ctrl",
            customdata=[p.name for p in ctrl],
            hovertemplate="<b>%{customdata}</b><br>E  %{x:.3f}<br>N  %{y:.3f}<extra>station / known</extra>"))

    if highlight and highlight in pts:
        p = pts[highlight]
        fig.add_trace(go.Scatter(x=[p.e], y=[p.n], mode="markers", name=f"Selected: {p.name}",
                                 marker=dict(size=26, color="rgba(245,158,11,0.15)",
                                             line=dict(width=3, color="#f59e0b")),
                                 hoverinfo="skip"))

    axis = dict(zeroline=False, showgrid=True, gridcolor="#e9eef5", gridwidth=1, showline=True,
                linecolor="#cbd5e1", mirror=True, ticks="outside", tickcolor="#cbd5e1",
                tickfont=dict(size=11, color="#64748b", family=FONT),
                title_font=dict(size=12, color="#334155", family=FONT), minor=dict(showgrid=True, gridcolor="#f3f6fa"))
    fig.update_layout(
        height=height, margin=dict(l=12, r=12, t=60, b=12), paper_bgcolor="#ffffff", plot_bgcolor="#fbfcfe",
        dragmode="pan", hovermode="closest", font=dict(family=FONT),
        hoverlabel=dict(bgcolor="#0b1f4b", font=dict(color="#fff", family=FONT, size=12), bordercolor="#0b1f4b"),
        legend=dict(orientation="h", x=0, y=1.0, yanchor="bottom", bgcolor="rgba(255,255,255,0)",
                    font=dict(size=11), groupclick="toggleitem"),
        xaxis=dict(title="Easting (m)", **axis),
        yaxis=dict(title="Northing (m)", scaleanchor="x", scaleratio=1, **axis),
    )
    # North arrow
    fig.add_annotation(xref="paper", yref="paper", x=0.02, y=0.98, xanchor="left", yanchor="top",
                       text="<b>N</b><br><span style='font-size:22px'>⬆</span>", showarrow=False,
                       font=dict(size=14, color="#0b1f4b", family=FONT), align="center",
                       bgcolor="rgba(255,255,255,0.92)", bordercolor="#cbd5e1", borderwidth=1, borderpad=6)
    return fig
