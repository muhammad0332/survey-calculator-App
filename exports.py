"""File exports: coordinates CSV and a CAD drawing (DXF R12, opens in AutoCAD,
BricsCAD, QGIS, Civil 3D and most survey software)."""

from __future__ import annotations

import csv
import io
import re

from surveycalc import format_dms


def coordinates_csv(result: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Point", "Code", "Source", "Easting", "Northing"])
    for p in result["points"].values():
        w.writerow([p.name, p.code, p.source, f"{p.e:.3f}", f"{p.n:.3f}"])
    return "\ufeff" + buf.getvalue()  # BOM so Excel reads ° and ″ correctly


def observations_csv(result: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Station", "Point", "Code", "Circle reading", "Correction", "Azimuth",
                "Distance", "Horizontal distance", "Departure", "Latitude",
                "Easting", "Northing", "Status", "Note"])
    for r in result["observations"]:
        f = lambda v: "" if v is None else f"{v:.3f}"
        w.writerow([r.station, r.name, r.code, format_dms(r.reading, 2), format_dms(r.correction, 2),
                    format_dms(r.azimuth, 2), f(r.slope_dist), f(r.hd), f(r.dep), f(r.lat),
                    f(r.e), f(r.n), r.status, r.message])
    return "\ufeff" + buf.getvalue()  # BOM so Excel reads ° and ″ correctly


# ---------------------------------------------------------------- DXF ----

def _layer(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_\-]", "_", name).upper()[:31] or "0"


def _pair(code: int, value) -> str:
    return f"{code}\n{value}\n"


def drawing_dxf(result: dict, text_height: float = 0.5, rays: bool = False) -> str:
    """Points (with labels), station symbols, shapes and optional rays."""
    ents: list[str] = []

    def text(x, y, s, layer, h=text_height):
        ents.append(_pair(0, "TEXT") + _pair(8, layer) + _pair(10, f"{x:.4f}") + _pair(20, f"{y:.4f}")
                    + _pair(30, 0) + _pair(40, h) + _pair(1, s))

    def line(x1, y1, x2, y2, layer):
        ents.append(_pair(0, "LINE") + _pair(8, layer) + _pair(10, f"{x1:.4f}") + _pair(20, f"{y1:.4f}")
                    + _pair(30, 0) + _pair(11, f"{x2:.4f}") + _pair(21, f"{y2:.4f}") + _pair(31, 0))

    def polyline(xs, ys, closed, layer):
        s = _pair(0, "POLYLINE") + _pair(8, layer) + _pair(66, 1) + _pair(10, 0) + _pair(20, 0) \
            + _pair(30, 0) + _pair(70, 1 if closed else 0)
        for x, y in zip(xs, ys):
            s += _pair(0, "VERTEX") + _pair(8, layer) + _pair(10, f"{x:.4f}") + _pair(20, f"{y:.4f}") + _pair(30, 0)
        s += _pair(0, "SEQEND") + _pair(8, layer)
        ents.append(s)

    stations = {s.station for s in result["setups"] if s.e is not None}
    pts = result["points"]

    if rays:
        for r in result["observations"]:
            if r.e is not None and r.station in pts:
                sp = pts[r.station]
                line(sp.e, sp.n, r.e, r.n, "RAYS")

    for p in pts.values():
        if p.name in stations or p.source == "control":
            # triangle symbol
            h = text_height * 1.2
            polyline([p.e, p.e + h * 0.866, p.e - h * 0.866], [p.n + h, p.n - h / 2, p.n - h / 2],
                     True, "STATIONS")
            text(p.e + h, p.n + h * 0.3, p.name, "STATION_LABELS", text_height * 1.3)
        else:
            layer = _layer(f"PTS_{p.source}")
            ents.append(_pair(0, "POINT") + _pair(8, layer) + _pair(10, f"{p.e:.4f}")
                        + _pair(20, f"{p.n:.4f}") + _pair(30, 0))
            ents.append(_pair(0, "CIRCLE") + _pair(8, layer) + _pair(10, f"{p.e:.4f}")
                        + _pair(20, f"{p.n:.4f}") + _pair(30, 0) + _pair(40, text_height * 0.25))
            text(p.e + text_height * 0.4, p.n + text_height * 0.2, p.name, "LABELS")

    for s in result["shapes"]:
        if len(s["e"]) >= 2:
            polyline(s["e"], s["n"], s["closed"] and len(s["e"]) > 2, _layer(f"SHAPE_{s['name']}"))

    return (_pair(0, "SECTION") + _pair(2, "HEADER") + _pair(9, "$ACADVER") + _pair(1, "AC1009")
            + _pair(9, "$INSUNITS") + _pair(70, 6) + _pair(0, "ENDSEC")
            + _pair(0, "SECTION") + _pair(2, "ENTITIES") + "".join(ents) + _pair(0, "ENDSEC")
            + _pair(0, "EOF"))
