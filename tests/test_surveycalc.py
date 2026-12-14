"""Checks the engine against values from the field sheet.

Run:  python -m pytest tests   (or: python tests/test_surveycalc.py)
"""

import json
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import surveycalc as sc  # noqa: E402


def close(a, b, tol=0.002):
    return abs(a - b) <= tol


def test_parse_angle_formats():
    expected = 122 + 32 / 60 + 5 / 3600
    for text in ["122°32′05″", "122d32'05\"", "122 32 05", "122-32-05", "122°32'05'"]:
        assert close(sc.parse_angle(text), expected, 1e-9), text
    assert sc.parse_angle("122.5") == 122.5
    assert sc.parse_angle("") is None


def test_parse_number_spreadsheet_styles():
    assert sc.parse_number("−20.304") == -20.304
    assert sc.parse_number("=+0.146") == 0.146
    assert sc.parse_number("20.713 m") == 20.713


def test_format_dms_rounding_carries():
    assert sc.format_dms(359.99999999) == "0°00′00″"
    assert sc.format_dms(39 + 43 / 60 + 36.67 / 3600, 2) == "39°43′36.67″"


def test_vertical_angle_reduction_face_right():
    hd, z = sc.reduce_distance(100.0, 270.0)
    assert close(hd, 100.0) and close(z, 90.0)
    hd, _ = sc.reduce_distance(100.0, 80.0)
    assert close(hd, 100 * math.sin(math.radians(80)))


def test_sample_project_matches_sheet():
    project = json.loads((ROOT / "sample_project.json").read_text(encoding="utf-8"))
    pts = sc.compute_project(project)["points"]
    sheet = {  # Easting, Northing as written in the field sheet
        "R1": (-20.304, -4.094), "C9": (11.906, -18.363), "R10": (89.722, 15.984),
        "C10": (8.361, -25.422), "M1": (80.146, -15.639),  # station I, corrected azimuths
        "D2": (66.389, -18.285), "TR11": (27.227, -7.532), "R37": (110.697, -20.196),
        "G5": (29.815, -3.924), "R38": (-18.887, -1.257), "G6": (-4.178, -10.585),  # J raw + correction
    }
    for name, (e, n) in sheet.items():
        assert close(pts[name].e, e) and close(pts[name].n, n), (name, pts[name])


def test_backsight_orientation():
    control = [{"name": "A", "e": 0, "n": 0}, {"name": "B", "e": 0, "n": 100}]
    # Circle reads 30° when pointed at B (true azimuth 0°): correction 30°
    setups = [{"station": "A", "mode": "backsight", "backsight": "B", "backsight_reading": "30 00 00"}]
    obs = [{"station": "A", "name": "P", "reading": "120 00 00", "distance": 10}]
    pts, *_ = sc.compute_radiation(control, setups, obs)
    assert close(pts["P"].e, 10) and close(pts["P"].n, 0)


def test_station_coordinates_from_another_station():
    control = [{"name": "A", "e": 0, "n": 0}]
    obs = [{"station": "B", "name": "P", "reading": "0", "distance": 5},  # B is unknown until A sees it
           {"station": "A", "name": "B", "reading": "90", "distance": 20}]
    pts, _, _, issues = sc.compute_radiation(control, [], obs)
    assert close(pts["P"].e, 20) and close(pts["P"].n, 5)
    assert not [i for i in issues if i.level == "error"]


def test_traverse_bowditch_closes():
    legs = [{"to": "B", "azimuth": "90", "distance": 100.0},
            {"to": "C", "azimuth": "180", "distance": 100.0},
            {"to": "D", "azimuth": "270", "distance": 100.02},
            {"to": "A", "azimuth": "0", "distance": 100.0}]
    res, _ = sc.compute_traverse({"name": "A", "e": 0, "n": 0}, legs, "loop")
    assert close(res["misclosure"], 0.02, 1e-6)
    assert close(res["rows"][-1]["adj_e"], 0, 1e-9) and close(res["rows"][-1]["adj_n"], 0, 1e-9)


def test_area_and_units():
    pts = {k: sc.Point(k, e, n) for k, e, n in [("a", 0, 0), ("b", 10, 0), ("c", 10, 10), ("d", 0, 10)]}
    shapes, _ = sc.compute_shapes([{"name": "sq", "points": "a b c d", "closed": True}], pts)
    assert close(shapes[0]["area"], 100) and close(shapes[0]["perimeter"], 40)
    assert close(shapes[0]["area_units"]["sqft"], 1076.391, 0.001)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok ", name)
