"""Survey calculation engine (pure Python, no UI dependencies).

Radiation (side-shot) surveys: an instrument stands on a station with known
coordinates, is oriented, and observes points by horizontal circle reading and
distance. This module turns those readings into coordinates and provides the
supporting tools: traverse closure with Bowditch adjustment, inverse
(join) calculations, areas, and data checks.

Angles are degrees everywhere internally. Azimuths are whole-circle bearings,
clockwise from grid north. Vertical angles are zenith angles (90° = level);
face-right readings near 270° are handled automatically.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, asdict
from typing import Iterable

# --------------------------------------------------------------------------
# Parsing and formatting
# --------------------------------------------------------------------------

_NUM = re.compile(r"\d+(?:\.\d+)?")
_MINUS = ("−", "–", "—")  # unicode minus, en dash, em dash


def _is_blank(value) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    return isinstance(value, str) and not value.strip()


def parse_number(value) -> float | None:
    """Read a number written the way spreadsheets and field books write it.

    Accepts '−20.304' (unicode minus), '=+0.146', '20.713 m', '1,234.5'.
    Returns None for a blank cell; raises ValueError for unreadable text.
    """
    if _is_blank(value):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip()
    for ch in _MINUS:
        s = s.replace(ch, "-")
    s = s.lstrip("=").replace(",", "").replace(" ", "")
    s = re.sub(r"[a-zA-Z]+$", "", s)  # trailing unit such as 'm'
    try:
        return float(s)
    except ValueError:
        raise ValueError(f"'{value}' is not a number") from None


def parse_angle(value) -> float | None:
    """Read an angle and return decimal degrees.

    DMS with any separators:  122°32′05″  122d32'05"  122 32 05  122-32-05.5
    A single number is decimal degrees: 122.5348
    Returns None for a blank cell; raises ValueError for unreadable text.
    """
    if _is_blank(value):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip()
    for ch in _MINUS:
        s = s.replace(ch, "-")
    negative = s.startswith("-")
    parts = _NUM.findall(s)
    if not parts:
        raise ValueError(f"'{value}' is not an angle")
    if len(parts) == 1:
        deg = float(parts[0])
    else:
        if len(parts) > 3:
            raise ValueError(f"'{value}' has too many parts for D M S")
        d = float(parts[0])
        m = float(parts[1])
        sec = float(parts[2]) if len(parts) == 3 else 0.0
        if m >= 60 or sec >= 60:
            raise ValueError(f"'{value}': minutes and seconds must be under 60")
        deg = d + m / 60 + sec / 3600
    return -deg if negative else deg


def format_dms(deg: float | None, sec_places: int = 0, normalize: bool = True) -> str:
    """Format decimal degrees as D°MM′SS″ (rounding carried correctly)."""
    if deg is None or (isinstance(deg, float) and math.isnan(deg)):
        return ""
    sign = ""
    if normalize:
        deg = deg % 360.0
    elif deg < 0:
        sign, deg = "-", -deg
    scale = 10 ** sec_places
    total = round(deg * 3600 * scale)
    d, rem = divmod(total, 3600 * scale)
    m, s = divmod(rem, 60 * scale)
    if normalize:
        d %= 360
    s_txt = f"{s / scale:0{3 + sec_places if sec_places else 2}.{sec_places}f}"
    return f"{sign}{int(d)}°{int(m):02d}′{s_txt}″"


def azimuth(de: float, dn: float) -> float:
    """Whole-circle azimuth (0–360°) of a line with components dE, dN."""
    return math.degrees(math.atan2(de, dn)) % 360.0


# --------------------------------------------------------------------------
# Area units
# --------------------------------------------------------------------------

SQFT_PER_SQM = 10.763910416709722


def area_units(area_m2: float, marla_sqft: float = 272.25) -> dict:
    """Area in common units. A kanal is 20 marla; the marla size varies by
    region (272.25 ft² standard, 225 ft² in some government schemes)."""
    sqft = area_m2 * SQFT_PER_SQM
    marla = sqft / marla_sqft
    return {
        "m2": area_m2,
        "hectare": area_m2 / 10_000,
        "acre": area_m2 / 4046.8564224,
        "sqft": sqft,
        "marla": marla,
        "kanal": marla / 20,
    }


def kanal_marla_text(marla_total: float) -> str:
    kanal, marla = divmod(marla_total, 20)
    return f"{int(kanal)} K {marla:.2f} M"


# --------------------------------------------------------------------------
# Data structures
# --------------------------------------------------------------------------


@dataclass
class Issue:
    level: str  # "error" | "warning" | "info"
    where: str
    message: str


@dataclass
class Point:
    name: str
    e: float
    n: float
    code: str = ""
    source: str = ""  # "control" | station name it was observed from
    z: float | None = None


@dataclass
class ObsResult:
    row: int
    station: str
    name: str
    code: str
    reading: float | None = None
    correction: float | None = None
    azimuth: float | None = None
    slope_dist: float | None = None
    zenith: float | None = None
    hd: float | None = None
    dep: float | None = None
    lat: float | None = None
    e: float | None = None
    n: float | None = None
    status: str = "ok"  # ok | error | unresolved | check
    message: str = ""


@dataclass
class SetupResult:
    station: str
    mode: str
    correction: float | None = None
    e: float | None = None
    n: float | None = None
    observations: int = 0
    status: str = "ok"
    message: str = ""


# --------------------------------------------------------------------------
# Radiation survey
# --------------------------------------------------------------------------

def reduce_distance(dist: float, vangle: float | None) -> tuple[float, float | None]:
    """Horizontal distance from a slope distance and zenith angle.

    Face-right zenith readings (180–360°) are converted to face left.
    With no vertical angle the distance is taken as horizontal already.
    """
    if vangle is None:
        return dist, None
    z = vangle % 360.0
    if z > 180.0:
        z = 360.0 - z
    return dist * math.sin(math.radians(z)), z


def _txt(v) -> str:
    return "" if _is_blank(v) else str(v).strip()


def compute_radiation(control: Iterable[dict], setups: Iterable[dict],
                      observations: Iterable[dict], steep_limit: float = 10.0):
    """Compute coordinates for every observation.

    control:      [{name, e, n, code}]                    known coordinates
    setups:       [{station, mode, correction, backsight, backsight_reading}]
                  mode: "north" (circle reads azimuth directly),
                        "correction" (azimuth = reading − correction),
                        "backsight"  (correction from a sight on a known point)
    observations: [{station, name, code, reading, distance, vangle}]

    Stations do not need to be control points: a station that was itself
    observed from another station gets its coordinates from that shot.
    Returns (points, obs_results, setup_results, issues).
    """
    issues: list[Issue] = []
    points: dict[str, Point] = {}

    for i, c in enumerate(control, start=1):
        name = _txt(c.get("name"))
        if not name:
            continue
        try:
            e, n = parse_number(c.get("e")), parse_number(c.get("n"))
        except ValueError as exc:
            issues.append(Issue("error", f"Control point {name}", str(exc)))
            continue
        if e is None or n is None:
            issues.append(Issue("error", f"Control point {name}", "Easting and Northing are both needed"))
            continue
        if name in points:
            issues.append(Issue("warning", f"Control point {name}", "Listed twice; the first entry is used"))
            continue
        points[name] = Point(name, e, n, _txt(c.get("code")), "control")

    # Setups by station
    setup_rows: dict[str, dict] = {}
    for s in setups:
        st = _txt(s.get("station"))
        if not st:
            continue
        if st in setup_rows:
            issues.append(Issue("warning", f"Setup {st}", "Station set up twice; the first orientation is used"))
            continue
        setup_rows[st] = s

    # Parse observations
    obs_by_station: dict[str, list[tuple[int, dict]]] = {}
    results: list[ObsResult] = []
    for row, o in enumerate(observations):
        st, name = _txt(o.get("station")), _txt(o.get("name"))
        if not st and not name:
            results.append(None)  # keep row numbering aligned
            continue
        r = ObsResult(row=row, station=st, name=name, code=_txt(o.get("code")))
        results.append(r)
        if not st or not name:
            r.status, r.message = "error", "Station and point name are both needed"
            continue
        try:
            r.reading = parse_angle(o.get("reading"))
            r.slope_dist = parse_number(o.get("distance"))
            va = parse_angle(o.get("vangle"))
        except ValueError as exc:
            r.status, r.message = "error", str(exc)
            continue
        if r.reading is None or r.slope_dist is None:
            r.status, r.message = "error", "Reading and distance are both needed"
            continue
        if r.slope_dist <= 0:
            r.status, r.message = "error", "Distance must be greater than zero"
            continue
        r.hd, r.zenith = reduce_distance(r.slope_dist, va)
        if r.zenith is not None and abs(r.zenith - 90.0) > steep_limit:
            issues.append(Issue("warning", f"{st} → {name}",
                                f"Vertical angle is {abs(r.zenith - 90):.1f}° from level; "
                                "check the reading (typing slip?)"))
        obs_by_station.setdefault(st, []).append((row, o))
        if st not in setup_rows:
            setup_rows[st] = {"station": st, "mode": "north", "_auto": True}

    # Repeated identical readings at one station (copy-paste slips)
    for st, rows in obs_by_station.items():
        seen: dict[tuple, str] = {}
        for row, _ in rows:
            r = results[row]
            key = (round(r.reading, 6), round(r.slope_dist, 4))
            if key in seen and seen[key] != r.name:
                issues.append(Issue("warning", f"Station {st}",
                                    f"{r.name} has the same reading and distance as {seen[key]}; "
                                    "possibly copied by mistake"))
            seen.setdefault(key, r.name)

    # Resolve stations iteratively: a station can be computed by another
    setup_results: dict[str, SetupResult] = {}
    pending = list(setup_rows)
    while pending:
        progressed = False
        for st in list(pending):
            s = setup_rows[st]
            mode = _txt(s.get("mode")) or "north"
            if st not in points:
                continue
            corr: float | None
            try:
                if mode == "correction":
                    corr = parse_angle(s.get("correction")) or 0.0
                elif mode == "backsight":
                    bs = _txt(s.get("backsight"))
                    bs_read = parse_angle(s.get("backsight_reading"))
                    if not bs or bs_read is None:
                        raise ValueError("Backsight point and backsight reading are both needed")
                    if bs not in points:
                        continue  # may become known later
                    if bs == st:
                        raise ValueError("Backsight cannot be the station itself")
                    bp, sp = points[bs], points[st]
                    corr = bs_read - azimuth(bp.e - sp.e, bp.n - sp.n)
                else:
                    corr = 0.0
            except ValueError as exc:
                setup_results[st] = SetupResult(st, mode, status="error", message=str(exc))
                for row, _ in obs_by_station.get(st, []):
                    if results[row].status == "ok":
                        results[row].status, results[row].message = "unresolved", "Station orientation has an error"
                pending.remove(st)
                progressed = True
                continue

            sp = points[st]
            sr = SetupResult(st, mode, corr % 360.0, sp.e, sp.n)
            if s.get("_auto"):
                sr.message = "No setup entered; circle assumed to read azimuth (correction 0)"
                issues.append(Issue("info", f"Station {st}", sr.message))
            setup_results[st] = sr
            for row, _ in obs_by_station.get(st, []):
                r = results[row]
                if r.status != "ok":
                    continue
                r.correction = sr.correction
                r.azimuth = (r.reading - sr.correction) % 360.0
                a = math.radians(r.azimuth)
                r.dep, r.lat = r.hd * math.sin(a), r.hd * math.cos(a)
                r.e, r.n = sp.e + r.dep, sp.n + r.lat
                sr.observations += 1
                if r.name in points:
                    p = points[r.name]
                    de, dn = r.e - p.e, r.n - p.n
                    diff = math.hypot(de, dn)
                    r.status = "check"
                    r.message = (f"Check shot on {r.name} (known from {p.source}): "
                                 f"differs by {diff:.3f} m (ΔE {de:+.3f}, ΔN {dn:+.3f})")
                    issues.append(Issue("warning" if diff > 0.05 else "info",
                                        f"{st} → {r.name}", r.message))
                else:
                    points[r.name] = Point(r.name, r.e, r.n, r.code, st)
            pending.remove(st)
            progressed = True
        if not progressed:
            break

    for st in pending:
        s = setup_rows[st]
        msg = ("Station coordinates are unknown: add it as a control point "
               "or observe it from another station")
        if st in points and _txt(s.get("mode")) == "backsight":
            msg = f"Backsight point '{_txt(s.get('backsight'))}' has no coordinates"
        setup_results[st] = SetupResult(st, _txt(s.get("mode")) or "north", status="error", message=msg)
        issues.append(Issue("error", f"Station {st}", msg))
        for row, _ in obs_by_station.get(st, []):
            r = results[row]
            if r.status == "ok":
                r.status, r.message = "unresolved", msg

    for r in results:
        if r is not None and r.status == "error":
            issues.append(Issue("error", f"Observation row {r.row + 1} ({r.station} → {r.name})", r.message))

    return points, [r for r in results if r is not None], list(setup_results.values()), issues


# --------------------------------------------------------------------------
# Traverse
# --------------------------------------------------------------------------

def compute_traverse(start: dict, legs: Iterable[dict], close_mode: str = "loop",
                     end: dict | None = None):
    """Traverse by azimuth and distance, with Bowditch (compass) adjustment.

    start: {name, e, n}; legs: [{to, azimuth, distance}]
    close_mode: "loop" (ends back on start), "known" (ends on `end` {e, n}),
                "open" (no check).
    """
    issues: list[Issue] = []
    try:
        e0, n0 = parse_number(start.get("e")), parse_number(start.get("n"))
    except ValueError as exc:
        return None, [Issue("error", "Traverse start", str(exc))]
    if e0 is None or n0 is None:
        return None, [Issue("error", "Traverse start", "Start Easting and Northing are needed")]

    rows = []
    e, n, total = e0, n0, 0.0
    prev = _txt(start.get("name")) or "Start"
    for i, leg in enumerate(legs, start=1):
        to = _txt(leg.get("to"))
        if not to and _is_blank(leg.get("azimuth")) and _is_blank(leg.get("distance")):
            continue
        try:
            az = parse_angle(leg.get("azimuth"))
            d = parse_number(leg.get("distance"))
        except ValueError as exc:
            issues.append(Issue("error", f"Traverse leg {i}", str(exc)))
            continue
        if az is None or d is None or d <= 0:
            issues.append(Issue("error", f"Traverse leg {i}", "Azimuth and a positive distance are needed"))
            continue
        a = math.radians(az)
        dep, lat = d * math.sin(a), d * math.cos(a)
        e, n = e + dep, n + lat
        total += d
        rows.append({"from": prev, "to": to or f"T{i}", "azimuth": az % 360, "distance": d,
                     "dep": dep, "lat": lat, "e": e, "n": n, "cum": total})
        prev = to or f"T{i}"

    if not rows:
        return None, issues + [Issue("info", "Traverse", "No legs entered")]

    result = {"rows": rows, "length": total, "close_mode": close_mode}
    if close_mode in ("loop", "known"):
        if close_mode == "loop":
            te, tn = e0, n0
        else:
            try:
                te, tn = parse_number((end or {}).get("e")), parse_number((end or {}).get("n"))
            except ValueError as exc:
                return result, issues + [Issue("error", "Traverse end", str(exc))]
            if te is None or tn is None:
                return result, issues + [Issue("error", "Traverse end", "End Easting and Northing are needed")]
        mis_e, mis_n = e - te, n - tn
        linear = math.hypot(mis_e, mis_n)
        result.update({
            "mis_e": mis_e, "mis_n": mis_n, "misclosure": linear,
            "mis_azimuth": azimuth(mis_e, mis_n) if linear else None,
            "precision": (total / linear) if linear > 1e-9 else None,
        })
        for r in rows:
            k = r["cum"] / total
            r["adj_e"] = r["e"] - mis_e * k
            r["adj_n"] = r["n"] - mis_n * k
        prev_e, prev_n = e0, n0
        for r in rows:
            de, dn = r["adj_e"] - prev_e, r["adj_n"] - prev_n
            r["adj_azimuth"], r["adj_distance"] = azimuth(de, dn), math.hypot(de, dn)
            prev_e, prev_n = r["adj_e"], r["adj_n"]
    return result, issues


# --------------------------------------------------------------------------
# Inverse, shapes, areas
# --------------------------------------------------------------------------

def inverse(p1: Point, p2: Point) -> dict:
    de, dn = p2.e - p1.e, p2.n - p1.n
    return {"from": p1.name, "to": p2.name, "de": de, "dn": dn,
            "distance": math.hypot(de, dn), "azimuth": azimuth(de, dn),
            "back_azimuth": (azimuth(de, dn) + 180.0) % 360.0}


def polygon_area(coords: list[tuple[float, float]]) -> float:
    """Signed shoelace area (positive = anticlockwise)."""
    a = 0.0
    for (x1, y1), (x2, y2) in zip(coords, coords[1:] + coords[:1]):
        a += x1 * y2 - x2 * y1
    return a / 2.0


def split_names(text) -> list[str]:
    if _is_blank(text):
        return []
    return [t for t in re.split(r"[,\s;]+", str(text).strip()) if t]


def compute_shapes(shapes: Iterable[dict], points: dict[str, Point], marla_sqft: float = 272.25):
    out, issues = [], []
    for s in shapes:
        name = _txt(s.get("name")) or "Shape"
        names = split_names(s.get("points"))
        if not names:
            continue
        missing = [p for p in names if p not in points]
        if missing:
            issues.append(Issue("warning", f"Shape {name}", "Unknown points: " + ", ".join(missing)))
        pts = [points[p] for p in names if p in points]
        closed = bool(s.get("closed"))
        if closed and len(pts) > 1 and pts[0].name == pts[-1].name:
            pts = pts[:-1]  # user repeated the first point to close it
        sides = []
        seq = pts + ([pts[0]] if closed and len(pts) > 2 else [])
        for a, b in zip(seq, seq[1:]):
            sides.append(inverse(a, b))
        perimeter = sum(x["distance"] for x in sides)
        area = None
        if closed and len(pts) >= 3:
            area = abs(polygon_area([(p.e, p.n) for p in pts]))
        out.append({"name": name, "closed": closed, "color": _txt(s.get("color")) or "#2563eb",
                    "points": [p.name for p in pts], "e": [p.e for p in pts], "n": [p.n for p in pts],
                    "sides": sides, "perimeter": perimeter, "area": area,
                    "area_units": area_units(area, marla_sqft) if area is not None else None})
    return out, issues


# --------------------------------------------------------------------------
# One-call entry point used by the app
# --------------------------------------------------------------------------

def compute_project(project: dict) -> dict:
    settings = project.get("settings", {}) or {}
    marla = parse_number(settings.get("marla_sqft")) or 272.25
    steep = parse_number(settings.get("steep_limit")) or 10.0

    points, obs, setups, issues = compute_radiation(
        project.get("control", []), project.get("setups", []),
        project.get("observations", []), steep_limit=steep)

    shapes, shape_issues = compute_shapes(project.get("shapes", []), points, marla)
    issues += shape_issues

    inverses = []
    for i, pair in enumerate(project.get("inverse", []), start=1):
        a, b = _txt(pair.get("from")), _txt(pair.get("to"))
        if not a and not b:
            continue
        if a in points and b in points:
            inverses.append(inverse(points[a], points[b]))
        else:
            issues.append(Issue("warning", f"Inverse row {i}", f"Unknown point: {a if a not in points else b}"))

    traverse, trav_issues = None, []
    trav = project.get("traverse") or {}
    if any(not _is_blank(l.get("distance")) for l in trav.get("legs", [])):
        traverse, trav_issues = compute_traverse(trav.get("start", {}), trav.get("legs", []),
                                                 trav.get("close_mode", "loop"), trav.get("end"))
        issues += trav_issues

    order = {"error": 0, "warning": 1, "info": 2}
    issues.sort(key=lambda x: order.get(x.level, 3))
    return {"points": points, "observations": obs, "setups": setups, "shapes": shapes,
            "inverses": inverses, "traverse": traverse, "issues": issues,
            "settings": {"marla_sqft": marla, "steep_limit": steep}}
