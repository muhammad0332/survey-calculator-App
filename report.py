"""Printable HTML report in the app's visual style."""

from __future__ import annotations

import datetime as dt

import surveycalc as sc
import ui
from drawing import make_figure

PRINT_CSS = """<style>
body{margin:0;padding:28px;background:#f6f8fc;font-family:Inter,Segoe UI,Arial,sans-serif;color:#0f172a}
.page{max-width:1200px;margin:0 auto}
.block{background:#fff;border:1px solid #e2e8f0;border-radius:14px;padding:18px;margin-bottom:18px;
  box-shadow:0 1px 2px rgba(15,23,42,.06),0 8px 24px rgba(15,23,42,.06)}
.tbl-wrap{max-height:none !important}
@media print{body{background:#fff;padding:0}.block{box-shadow:none;break-inside:avoid}.hero{box-shadow:none}
  *{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
</style>"""


def build(R: dict, project_name: str, coord_cols, coord_rows, coord_groups, obs_cols, obs_rows,
          drawing_opts: dict) -> str:
    fig = make_figure(R, height=780, **drawing_opts)
    plot = fig.to_html(full_html=False, include_plotlyjs="cdn", config={"displaylogo": False})
    pts = R["points"]
    areas = [s for s in R["shapes"] if s["area"] is not None]
    total = sum(s["area"] for s in areas)
    chips = [f"Generated {dt.datetime.now():%d %b %Y, %H:%M}", f"{len(pts)} points"]
    if areas:
        chips.append(f"{total:,.2f} m² surveyed")

    parts = [ui.hero(project_name or "Survey project", chips)]
    parts.append('<div class="block">' + ui.section("🗺️", "Plan drawing") + plot + "</div>")
    if R["shapes"]:
        cards = "".join(ui.shape_card(s, sc.kanal_marla_text(s["area_units"]["marla"]) if s["area_units"] else "")
                        for s in R["shapes"])
        parts.append('<div class="block">' + ui.section("▱", "Shapes and areas")
                     + f'<div class="shapes">{cards}</div></div>')
    parts.append('<div class="block">' + ui.section("📍", "Coordinates")
                 + ui.table(coord_cols, coord_rows, 100000, coord_groups) + "</div>")
    tr = R["traverse"]
    if tr and "misclosure" in tr:
        parts.append('<div class="block">' + ui.section("⟲", "Traverse") + ui.metrics([
            ("Length", f"{tr['length']:.3f} m"), ("Misclosure", f"{tr['misclosure']:.4f} m"),
            ("Precision", f"1 : {tr['precision']:,.0f}" if tr["precision"] else "Perfect"),
            ("ΔE / ΔN", f"{tr['mis_e']:+.3f} / {tr['mis_n']:+.3f}")]) + "</div>")
    parts.append('<div class="block">' + ui.section("🧮", "Field observations and calculations")
                 + ui.table(obs_cols, obs_rows, 100000) + "</div>")
    if R["issues"]:
        parts.append('<div class="block">' + ui.section("⚠️", "Checks")
                     + "".join(ui.issue(i.level, i.where, i.message) for i in R["issues"]) + "</div>")
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{ui.esc(project_name)} – survey report</title>"
            f"<meta name='viewport' content='width=device-width,initial-scale=1'>{ui.CSS}{PRINT_CSS}</head>"
            f"<body><div class='page'>{''.join(parts)}</div></body></html>")
