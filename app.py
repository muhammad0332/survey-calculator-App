"""Survey Calculator – Streamlit app.

Run locally:   streamlit run app.py
Deploy:        push this folder to GitHub and create an app on Streamlit
               Community Cloud with app.py as the entry point.

Layout: all data entry lives in the sidebar; the main area shows results
in tabs (plan, coordinates, calculations, areas, traverse, inverse, checks,
export). Calculations are in surveycalc.py, styling in ui.py.
"""

from __future__ import annotations

import datetime as dt
import json
import pathlib
import re

import pandas as pd
import streamlit as st

import report
import surveycalc as sc
import ui
from drawing import make_figure
from exports import coordinates_csv, drawing_dxf, observations_csv

HERE = pathlib.Path(__file__).parent
SAMPLE = HERE / "sample_project.json"

st.set_page_config(page_title="Survey Calculator", page_icon="📐", layout="wide",
                   initial_sidebar_state="expanded")
st.markdown(ui.CSS, unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Project state
# ---------------------------------------------------------------------------

COLS = {
    "control": ["name", "e", "n", "code"],
    "setups": ["station", "mode", "correction", "backsight", "backsight_reading"],
    "observations": ["station", "name", "code", "reading", "distance", "vangle"],
    "shapes": ["name", "points", "closed", "color"],
    "inverse": ["from", "to"],
    "legs": ["to", "azimuth", "distance"],
}
NUMERIC = {"e", "n", "distance"}
MODES = ["north", "correction", "backsight"]


def _num(v):
    try:
        return sc.parse_number(v)
    except ValueError:
        return None


def to_df(rows: list[dict], kind: str) -> pd.DataFrame:
    cols = COLS[kind]
    df = pd.DataFrame(rows or [], columns=cols)
    for c in cols:
        if c in NUMERIC:
            df[c] = pd.to_numeric(df[c].map(_num), errors="coerce")
        elif c == "closed":
            df[c] = df[c].fillna(False).astype(bool)
        else:
            df[c] = df[c].fillna("").astype(str)
    return df


def from_df(df: pd.DataFrame) -> list[dict]:
    out = []
    for rec in df.to_dict("records"):
        clean = {k: (None if isinstance(v, float) and pd.isna(v) else v) for k, v in rec.items()}
        if any(v not in (None, "", False) for v in clean.values()):
            out.append(clean)
    return out


def blank_project() -> dict:
    return {
        "name": "New project",
        "control": [{"name": "A", "e": 1000.0, "n": 1000.0, "code": "Station"}],
        "setups": [{"station": "A", "mode": "north", "correction": "", "backsight": "", "backsight_reading": ""}],
        "observations": [], "shapes": [], "inverse": [],
        "traverse": {"start": {"name": "A", "e": 1000.0, "n": 1000.0}, "legs": [], "close_mode": "loop",
                     "end": {"e": None, "n": None}},
        "settings": {"marla_sqft": 272.25, "steep_limit": 10},
    }


def load_project(project: dict):
    """Replace the working project; editors are recreated with new keys."""
    base = blank_project()
    base.update(project or {})
    st.session_state.project = base
    st.session_state.ver = st.session_state.get("ver", 0) + 1


if "project" not in st.session_state:
    load_project(json.loads(SAMPLE.read_text(encoding="utf-8")))

P = st.session_state.project
V = st.session_state.ver
actions: dict = {}  # deferred actions that need the live project

# ---------------------------------------------------------------------------
# Sidebar – data entry
# ---------------------------------------------------------------------------

with st.sidebar:
    st.markdown(ui.side_brand(), unsafe_allow_html=True)

    # Project -------------------------------------------------------------
    with st.expander("📁  Project", expanded=False):
        project_name = st.text_input("Project name", P.get("name", ""), key=f"pname_{V}")
        b1, b2 = st.columns(2)
        if b1.button("✨ New project", width="stretch"):
            load_project(blank_project())
            st.rerun()
        if b2.button("📂 Load sample", width="stretch"):
            load_project(json.loads(SAMPLE.read_text(encoding="utf-8")))
            st.rerun()
        st.markdown(ui.side_label("Open a saved project"), unsafe_allow_html=True)
        up = st.file_uploader("Project file", type=["json"], label_visibility="collapsed", key=f"pj_{V}")
        if up is not None and st.button("Open project", width="stretch"):
            try:
                load_project(json.loads(up.getvalue().decode("utf-8")))
                st.rerun()
            except (ValueError, UnicodeDecodeError) as exc:
                st.error(f"Not a valid project file: {exc}")
        st.markdown(ui.side_label("Import observations (CSV / Excel)"), unsafe_allow_html=True)
        st.markdown(ui.hint("Columns are matched by name: <b>Station, Point, Code, Reading</b> "
                            "(or Azimuth / HCR), <b>Distance, Vertical</b> (or VA / Zenith)."),
                    unsafe_allow_html=True)
        imp = st.file_uploader("Observation file", type=["csv", "xlsx", "xls"],
                               label_visibility="collapsed", key=f"imp_{V}")
        imp_station = st.text_input("Station for rows without one", "", key=f"imps_{V}")
        imp_mode = st.radio("Imported rows", ["Add to existing", "Replace existing"], horizontal=True,
                            key=f"impm_{V}")
        if imp is not None and st.button("⬆ Import", width="stretch"):
            actions["import"] = (imp, imp_station, imp_mode)

    st.markdown(ui.side_label("Survey data"), unsafe_allow_html=True)

    # Known points ----------------------------------------------------------
    with st.expander("📌  1 · Known points", expanded=False):
        st.markdown(ui.hint("Stations and any point with known coordinates. A station observed from "
                            "another station does not need to be listed."), unsafe_allow_html=True)
        control_df = st.data_editor(
            to_df(P["control"], "control"), key=f"control_{V}", num_rows="dynamic",
            width="stretch", hide_index=True,
            column_config={
                "name": st.column_config.TextColumn("Point", required=True, width="small"),
                "e": st.column_config.NumberColumn("Easting", format="%.3f", step=0.001),
                "n": st.column_config.NumberColumn("Northing", format="%.3f", step=0.001),
                "code": st.column_config.TextColumn("Code", width="small"),
            })

    # Setups ------------------------------------------------------------------
    with st.expander("🔭  2 · Instrument setups", expanded=False):
        st.markdown(ui.hint("<b>north</b>: circle reads azimuth · <b>correction</b>: azimuth = reading − "
                            "correction · <b>backsight</b>: correction from a reading on a known point."),
                    unsafe_allow_html=True)
        setups_df = st.data_editor(
            to_df(P["setups"], "setups"), key=f"setups_{V}", num_rows="dynamic",
            width="stretch", hide_index=True,
            column_config={
                "station": st.column_config.TextColumn("Station", required=True, width="small"),
                "mode": st.column_config.SelectboxColumn("Orientation", options=MODES, default="north",
                                                         required=True),
                "correction": st.column_config.TextColumn("Correction", help="D M S, e.g. 39 43 36.67"),
                "backsight": st.column_config.TextColumn("Backsight", width="small"),
                "backsight_reading": st.column_config.TextColumn("BS reading", help="D M S"),
            })

    # Observations ---------------------------------------------------------
    with st.expander("📝  3 · Observations", expanded=True):
        station_opts = list(dict.fromkeys(
            [str(x) for x in setups_df["station"].tolist() + control_df["name"].tolist() if str(x).strip()]))
        with st.form("quick_add", clear_on_submit=True, border=False):
            st.markdown(ui.side_label("Quick add"), unsafe_allow_html=True)
            q1, q2, q3 = st.columns([1, 1, 1])
            q_station = q1.selectbox("Station", station_opts or ["—"])
            q_name = q2.text_input("Point", placeholder="e.g. R44")
            q_code = q3.text_input("Code", placeholder="Road")
            q4, q5, q6 = st.columns([1.3, 1, 1])
            q_reading = q4.text_input("Horizontal reading", placeholder="122 32 05")
            q_dist = q5.text_input("Distance (m)", placeholder="24.308")
            q_va = q6.text_input("Vertical", placeholder="optional")
            if st.form_submit_button("➕ Add observation", width="stretch"):
                actions["add"] = {"station": q_station, "name": q_name.strip(), "code": q_code.strip(),
                                  "reading": q_reading.strip(), "distance": q_dist.strip(),
                                  "vangle": q_va.strip()}
        st.markdown(ui.side_label("All observations"), unsafe_allow_html=True)
        st.markdown(ui.hint("Angles: 122°32′05″, 122 32 05 or 122-32-05. Leave <b>Vertical</b> blank when "
                            "the distance is horizontal. You can paste rows from Excel."),
                    unsafe_allow_html=True)
        obs_df = st.data_editor(
            to_df(P["observations"], "observations"), key=f"obs_{V}", num_rows="dynamic",
            width="stretch", hide_index=True, height=360,
            column_config={
                "station": st.column_config.TextColumn("Stn", width="small", required=True),
                "name": st.column_config.TextColumn("Point", width="small", required=True),
                "code": st.column_config.TextColumn("Code", width="small"),
                "reading": st.column_config.TextColumn("H. reading"),
                "distance": st.column_config.NumberColumn("Dist.", format="%.3f", step=0.001, width="small"),
                "vangle": st.column_config.TextColumn("Vertical", width="small"),
            })

    # Shapes ------------------------------------------------------------------
    with st.expander("▱  4 · Shapes & parcels", expanded=False):
        st.markdown(ui.hint("Points in order, separated by commas. Tick <b>Closed</b> for a parcel to get "
                            "its area."), unsafe_allow_html=True)
        shapes_df = st.data_editor(
            to_df(P["shapes"], "shapes"), key=f"shapes_{V}", num_rows="dynamic",
            width="stretch", hide_index=True,
            column_config={
                "name": st.column_config.TextColumn("Name", required=True),
                "points": st.column_config.TextColumn("Points in order", width="medium"),
                "closed": st.column_config.CheckboxColumn("Closed", default=True, width="small"),
                "color": st.column_config.TextColumn("Colour", default="#2563eb", width="small",
                                                     help="e.g. #16a34a or red"),
            })

    # Traverse ----------------------------------------------------------------
    with st.expander("⟲  5 · Traverse", expanded=False):
        T = P.get("traverse") or blank_project()["traverse"]
        t1, t2, t3 = st.columns(3)
        t_start_name = t1.text_input("Start point", str(T["start"].get("name") or ""), key=f"tsn_{V}")
        t_start_e = t2.number_input("Start E", value=float(_num(T["start"].get("e")) or 0.0),
                                    format="%.3f", key=f"tse_{V}")
        t_start_n = t3.number_input("Start N", value=float(_num(T["start"].get("n")) or 0.0),
                                    format="%.3f", key=f"tsnn_{V}")
        close_labels = {"loop": "Closed loop (returns to start)", "known": "Ends on a known point",
                        "open": "Open (no check)"}
        t_mode = st.selectbox("Closure", list(close_labels), format_func=close_labels.get,
                              index=list(close_labels).index(T.get("close_mode", "loop")), key=f"tm_{V}")
        t_end = {"e": None, "n": None}
        if t_mode == "known":
            e1, e2 = st.columns(2)
            t_end["e"] = e1.number_input("End E", value=float(_num((T.get("end") or {}).get("e")) or 0.0),
                                         format="%.3f", key=f"tee_{V}")
            t_end["n"] = e2.number_input("End N", value=float(_num((T.get("end") or {}).get("n")) or 0.0),
                                         format="%.3f", key=f"ten_{V}")
        legs_df = st.data_editor(
            to_df(T.get("legs", []), "legs"), key=f"legs_{V}", num_rows="dynamic",
            width="stretch", hide_index=True,
            column_config={
                "to": st.column_config.TextColumn("To point", width="small"),
                "azimuth": st.column_config.TextColumn("Azimuth (D M S)"),
                "distance": st.column_config.NumberColumn("Distance", format="%.3f", step=0.001),
            })

    # Inverse -------------------------------------------------------------------
    with st.expander("↔  6 · Inverse (join)", expanded=False):
        st.markdown(ui.hint("Distance and azimuth between any two points."), unsafe_allow_html=True)
        inv_df = st.data_editor(
            to_df(P["inverse"], "inverse"), key=f"inv_{V}", num_rows="dynamic",
            width="stretch", hide_index=True,
            column_config={"from": st.column_config.TextColumn("From"),
                           "to": st.column_config.TextColumn("To")})

    # Settings ----------------------------------------------------------------
    st.markdown(ui.side_label("Preferences"), unsafe_allow_html=True)
    with st.expander("⚙️  Settings", expanded=False):
        sett = P.get("settings", {})
        decimals = st.slider("Coordinate decimals", 2, 4, 3, key="dec")
        cur_marla = float(sett.get("marla_sqft", 272.25))
        marla_choice = st.selectbox(
            "Marla size", ["272.25 ft² (standard)", "225 ft² (some govt. schemes)", "Custom"],
            index=1 if cur_marla == 225 else (0 if cur_marla == 272.25 else 2), key=f"marla_{V}")
        if marla_choice.startswith("Custom"):
            marla_sqft = st.number_input("Square feet per marla", 100.0, 500.0, cur_marla, key=f"marlac_{V}")
        else:
            marla_sqft = 225.0 if marla_choice.startswith("225") else 272.25
        steep_limit = st.number_input("Warn when a sight is steeper than (°)", 1.0, 45.0,
                                      float(sett.get("steep_limit", 10)), key=f"steep_{V}")

# ---------------------------------------------------------------------------
# Compute
# ---------------------------------------------------------------------------

live = {
    "name": project_name,
    "control": from_df(control_df),
    "setups": from_df(setups_df),
    "observations": from_df(obs_df),
    "shapes": from_df(shapes_df),
    "inverse": from_df(inv_df),
    "traverse": {"start": {"name": t_start_name, "e": t_start_e, "n": t_start_n},
                 "legs": from_df(legs_df), "close_mode": t_mode, "end": t_end},
    "settings": {"marla_sqft": marla_sqft, "steep_limit": steep_limit},
}

if "add" in actions:
    a = actions["add"]
    if a["name"] and a["reading"] and a["distance"]:
        live["observations"].append(a)
        load_project(live)
        st.session_state.flash = f"Added {a['station']} → {a['name']}"
        st.rerun()
    else:
        st.session_state.flash = "To add an observation, fill in Point, Horizontal reading and Distance."

if "import" in actions:
    imp, imp_station, imp_mode = actions["import"]
    try:
        raw = (pd.read_csv(imp, dtype=str) if imp.name.lower().endswith(".csv")
               else pd.read_excel(imp, dtype=str))
        aliases = {
            "station": ["station", "stn", "setup", "instrument", "occupied"],
            "name": ["name", "point name", "point", "pt", "target", "to", "id"],
            "code": ["code", "description", "desc", "feature"],
            "reading": ["reading", "hcr", "hz", "horizontal", "azimuth", "bearing", "angle", "h.d"],
            "distance": ["distance", "dist", "sd", "hd", "length"],
            "vangle": ["vertical", "va", "zenith", "v.angle", "vangle", "vcr"],
        }
        norm = {re.sub(r"\s+", " ", str(c).strip().lower()): c for c in raw.columns}
        mapping: dict = {}
        for target, names in aliases.items():
            for n_ in names:
                hit = next((orig for key, orig in norm.items()
                            if (key == n_ or key.startswith(n_)) and orig not in mapping.values()), None)
                if hit is not None:
                    mapping[target] = hit
                    break
        rows = []
        for _, r in raw.iterrows():
            row = {k: ("" if pd.isna(r[v]) else str(r[v])) for k, v in mapping.items()}
            if not row.get("station"):
                row["station"] = imp_station
            if row.get("name"):
                rows.append(row)
        live["observations"] = ([] if imp_mode.startswith("Replace") else live["observations"]) + rows
        load_project(live)
        st.session_state.flash = f"Imported {len(rows)} observations"
        st.rerun()
    except Exception as exc:  # noqa: BLE001 – show any read problem to the user
        st.session_state.flash = f"Could not import: {exc}"

R = sc.compute_project(live)
points = R["points"]
issues = R["issues"]
n_err = sum(i.level == "error" for i in issues)
n_warn = sum(i.level == "warning" for i in issues)
FMT = f"{{:.{decimals}f}}"


def f(v, fmt=None):
    return "" if v is None else (fmt or FMT).format(v)


# ---------------------------------------------------------------------------
# Header and summary cards
# ---------------------------------------------------------------------------

areas = [s for s in R["shapes"] if s["area"] is not None]
total_area = sum(s["area"] for s in areas)
total_units = sc.area_units(total_area, marla_sqft) if areas else None
stations_ok = [s for s in R["setups"] if s.status == "ok"]

st.markdown(ui.hero(project_name or "Untitled project", [
    f"📅 {dt.date.today():%d %b %Y}",
    f"🔭 {len(stations_ok)} station{'s' if len(stations_ok) != 1 else ''}",
    f"📏 1 marla = {marla_sqft:g} ft²",
]), unsafe_allow_html=True)

if "flash" in st.session_state:
    msg = st.session_state.pop("flash")
    (st.success if msg.startswith(("Added", "Imported")) else st.warning)(msg)

st.markdown(ui.kpis([
    ("📍", f"{len(points)}", "Points with coordinates", f"{len(R['observations'])} observations", "#2563eb"),
    ("🔭", f"{len(stations_ok)}", "Stations computed", ", ".join(s.station for s in stations_ok)[:40], "#7c3aed"),
    ("▱", f"{total_area:,.1f} m²" if areas else "—", "Surveyed area",
     sc.kanal_marla_text(total_units["marla"]) if total_units else "Add a closed shape", "#059669"),
    ("⚠️", f"{n_warn}", "Warnings", "See the Checks tab" if n_warn else "All clear", "#d97706"),
    ("⛔", f"{n_err}", "Errors", "Fix before using results" if n_err else "None", "#dc2626"),
]), unsafe_allow_html=True)

tabs = st.tabs(["🗺️ Plan drawing", "📍 Coordinates", "🧮 Calculations", "▱ Shapes & areas",
                "⟲ Traverse", "↔ Inverse", f"⚠️ Checks ({n_err + n_warn})", "⬇️ Export"])

# ---------------------------------------------------------------------------
# Shared table data
# ---------------------------------------------------------------------------

COORD_COLS = [("Point", "Point"), ("Code", "Code"), ("Azimuth", "Azimuth"), ("Distance", "Distance (m)#"),
              ("Departure", "Departure ΔE#"), ("Latitude", "Latitude ΔN#"),
              ("Easting", "Easting#"), ("Northing", "Northing#")]


def coord_rows(station_filter=None, search=""):
    rows, groups = [], []
    known = [p for p in points.values() if p.source == "control"]
    if not station_filter or "Known" in station_filter:
        if known:
            groups.append((len(rows), "Known points"))
            for p in known:
                if search and search.lower() not in p.name.lower():
                    continue
                rows.append({"Point": p.name, "Code": p.code, "Easting": f(p.e), "Northing": f(p.n)})
    by_station: dict[str, list] = {}
    for r in R["observations"]:
        if r.e is not None:
            by_station.setdefault(r.station, []).append(r)
    for stn, obs in by_station.items():
        if station_filter and stn not in station_filter:
            continue
        sel = [r for r in obs if not search or search.lower() in r.name.lower()]
        if not sel:
            continue
        sp = points.get(stn)
        groups.append((len(rows), f"Station {stn}" + (f"  ·  E {f(sp.e)}  N {f(sp.n)}" if sp else "")))
        for r in sel:
            rows.append({"Point": r.name, "Code": r.code, "Azimuth": sc.format_dms(r.azimuth, 2),
                         "Distance": f(r.hd), "Departure": f(r.dep), "Latitude": f(r.lat),
                         "Easting": f(r.e), "Northing": f(r.n)})
    return rows, groups


STATUS = {"ok": ("OK", "ok"), "check": ("Check shot", "info"), "error": ("Error", "err"),
          "unresolved": ("Not computed", "warn")}
OBS_COLS = [("Station", "Stn"), ("Point", "Point"), ("Code", "Code"), ("Reading", "H. reading"),
            ("Correction", "Correction"), ("Azimuth", "Azimuth"), ("SD", "Distance#"), ("Zenith", "Zenith"),
            ("HD", "Hor. dist#"), ("Departure", "Departure ΔE#"), ("Latitude", "Latitude ΔN#"),
            ("Easting", "Easting#"), ("Northing", "Northing#"), ("Status", "Status"), ("Note", "Note")]


def obs_rows():
    out = []
    for r in R["observations"]:
        label, kind = STATUS.get(r.status, (r.status, "info"))
        out.append({"Station": r.station, "Point": r.name, "Code": r.code,
                    "Reading": sc.format_dms(r.reading, 2) if r.reading is not None else "",
                    "Correction": sc.format_dms(r.correction, 2) if r.correction is not None else "",
                    "Azimuth": sc.format_dms(r.azimuth, 2) if r.azimuth is not None else "",
                    "SD": f(r.slope_dist), "Zenith": sc.format_dms(r.zenith) if r.zenith is not None else "",
                    "HD": f(r.hd), "Departure": f(r.dep), "Latitude": f(r.lat),
                    "Easting": f(r.e), "Northing": f(r.n), "Status": ui.pill(label, kind), "Note": r.message})
    return out


def card(icon, title, desc=""):
    c = st.container(border=True)
    c.markdown(ui.section(icon, title, desc), unsafe_allow_html=True)
    return c


# ---------------------------------------------------------------------------
# 🗺️ Plan drawing
# ---------------------------------------------------------------------------

with tabs[0]:
    with st.container(border=True):
        tb = st.columns([1, 1, 1, 1, 1.5, 1.8], vertical_alignment="center")
        show_labels = tb[0].toggle("Labels", True)
        show_sides = tb[1].toggle("Lengths", True)
        show_areas = tb[2].toggle("Areas", True)
        show_rays = tb[3].toggle("Rays", False)
        color_by = tb[4].segmented_control("Colour by", ["Station", "Code"], default="Station",
                                           label_visibility="collapsed") or "Station"
        hl = tb[5].selectbox("Find point", [""] + sorted(points), index=0, label_visibility="collapsed",
                             format_func=lambda x: x or "🔍  Find a point…")
        if hl:
            p = points[hl]
            st.markdown(ui.metrics([("Point", p.name), ("Easting", f(p.e)), ("Northing", f(p.n)),
                                    ("From", "known" if p.source == "control" else f"station {p.source}")]),
                        unsafe_allow_html=True)
        if points:
            fig = make_figure(R, show_labels, show_rays, show_sides, color_by, hl, height=740,
                              show_areas=show_areas)
            st.plotly_chart(fig, width="stretch", config={
                "scrollZoom": True, "displaylogo": False,
                "modeBarButtonsToRemove": ["select2d", "lasso2d", "autoScale2d"],
                "toImageButtonOptions": {"format": "png", "scale": 3,
                                         "filename": (project_name or "survey").replace(" ", "_")}})
            st.caption("Scroll to zoom · drag to pan · double-click to fit · camera icon saves a PNG · "
                       "click a legend entry to hide it")
        else:
            st.markdown(ui.empty("🗺️", "No points yet. Enter known points and observations in the sidebar."),
                        unsafe_allow_html=True)

DRAW_OPTS = dict(show_labels=show_labels, show_rays=show_rays, show_sides=show_sides, color_by=color_by,
                 show_areas=show_areas)

# ---------------------------------------------------------------------------
# 📍 Coordinates
# ---------------------------------------------------------------------------

with tabs[1]:
    with card("📍", "Coordinate sheet", "Same layout as the field sheet"):
        stn_names = ["Known"] + list(dict.fromkeys(r.station for r in R["observations"] if r.e is not None))
        c1, c2 = st.columns([3, 1])
        sel = c1.pills("Show", stn_names, selection_mode="multi", default=stn_names,
                       format_func=lambda s: "Known points" if s == "Known" else f"Station {s}")
        search = c2.text_input("Search point", placeholder="e.g. R1", label_visibility="collapsed")
        rows, groups = coord_rows(sel or [], search)
        if rows:
            st.markdown(ui.table(COORD_COLS, rows, 620, groups), unsafe_allow_html=True)
        else:
            st.markdown(ui.empty("📍", "Nothing to show for this filter."), unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# 🧮 Calculations
# ---------------------------------------------------------------------------

with tabs[2]:
    with card("🔭", "Station orientation"):
        st.markdown(ui.table(
            [("Station", "Station"), ("Mode", "Orientation"), ("E", "Easting#"), ("N", "Northing#"),
             ("Corr", "Correction"), ("Obs", "Observations#"), ("Status", "Status"), ("Note", "Note")],
            [{"Station": s.station, "Mode": s.mode, "E": f(s.e), "N": f(s.n),
              "Corr": sc.format_dms(s.correction, 2) if s.correction is not None else "",
              "Obs": str(s.observations),
              "Status": ui.pill("OK", "ok") if s.status == "ok" else ui.pill("Error", "err"),
              "Note": s.message} for s in R["setups"]], 300), unsafe_allow_html=True)
    with card("🧮", "Every observation, step by step",
              "Azimuth = reading − correction · ΔE = HD·sin(Az) · ΔN = HD·cos(Az)"):
        if R["observations"]:
            st.markdown(ui.table(OBS_COLS, obs_rows(), 640), unsafe_allow_html=True)
        else:
            st.markdown(ui.empty("🧮", "No observations yet."), unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# ▱ Shapes & areas
# ---------------------------------------------------------------------------

with tabs[3]:
    if R["shapes"]:
        cards = "".join(ui.shape_card(s, sc.kanal_marla_text(s["area_units"]["marla"]) if s["area_units"] else "")
                        for s in R["shapes"])
        st.markdown(f'<div class="shapes">{cards}</div>', unsafe_allow_html=True)
        st.write("")
        with card("📐", "Area summary", f"1 marla = {marla_sqft:g} ft² · 1 kanal = 20 marla"):
            st.markdown(ui.table(
                [("Shape", "Shape"), ("Type", "Type"), ("Pts", "Points#"), ("Per", "Perimeter (m)#"),
                 ("m2", "Area m²#"), ("ft2", "Area ft²#"), ("Marla", "Marla#"), ("KM", "Kanal–Marla"),
                 ("Acre", "Acre#"), ("Ha", "Hectare#")],
                [{"Shape": s["name"], "Type": ui.pill("Parcel" if s["closed"] else "Line", "st"),
                  "Pts": str(len(s["points"])), "Per": f(s["perimeter"], "{:,.3f}"),
                  "m2": f(s["area"], "{:,.3f}"),
                  "ft2": f(s["area_units"] and s["area_units"]["sqft"], "{:,.2f}"),
                  "Marla": f(s["area_units"] and s["area_units"]["marla"], "{:.3f}"),
                  "KM": sc.kanal_marla_text(s["area_units"]["marla"]) if s["area_units"] else "",
                  "Acre": f(s["area_units"] and s["area_units"]["acre"], "{:.4f}"),
                  "Ha": f(s["area_units"] and s["area_units"]["hectare"], "{:.4f}")} for s in R["shapes"]],
                400), unsafe_allow_html=True)
        with card("📏", "Side lengths and bearings"):
            pick = st.selectbox("Shape", [s["name"] for s in R["shapes"]], label_visibility="collapsed")
            s = next(x for x in R["shapes"] if x["name"] == pick)
            st.markdown(ui.table(
                [("From", "From"), ("To", "To"), ("D", "Distance (m)#"), ("Az", "Azimuth"), ("Back", "Back azimuth")],
                [{"From": x["from"], "To": x["to"], "D": f(x["distance"], "{:.3f}"),
                  "Az": sc.format_dms(x["azimuth"]), "Back": sc.format_dms(x["back_azimuth"])} for x in s["sides"]],
                420), unsafe_allow_html=True)
    else:
        st.markdown(ui.empty("▱", "No shapes yet. Add one in the sidebar under 4 · Shapes & parcels, "
                                  "e.g. points C1, C2, C3, C4 with Closed ticked."), unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# ⟲ Traverse
# ---------------------------------------------------------------------------

with tabs[4]:
    tr = R["traverse"]
    if tr:
        with card("⟲", "Traverse adjustment", "Bowditch (compass) rule"):
            if "misclosure" in tr:
                st.markdown(ui.metrics([
                    ("Total length", f"{tr['length']:.3f} m"), ("Linear misclosure", f"{tr['misclosure']:.4f} m"),
                    ("Precision", f"1 : {tr['precision']:,.0f}" if tr["precision"] else "Perfect"),
                    ("ΔE / ΔN", f"{tr['mis_e']:+.4f} / {tr['mis_n']:+.4f}")]), unsafe_allow_html=True)
                if tr["precision"] and tr["precision"] < 5000:
                    st.warning("Precision is worse than 1:5000. Check the legs before adjusting.")
            st.markdown(ui.table(
                [("From", "From"), ("To", "To"), ("Az", "Azimuth"), ("D", "Distance#"), ("dE", "ΔE#"),
                 ("dN", "ΔN#"), ("E", "Easting#"), ("N", "Northing#"), ("aE", "Adj. Easting#"),
                 ("aN", "Adj. Northing#"), ("aAz", "Adj. azimuth"), ("aD", "Adj. distance#")],
                [{"From": r["from"], "To": r["to"], "Az": sc.format_dms(r["azimuth"]), "D": f(r["distance"]),
                  "dE": f(r["dep"]), "dN": f(r["lat"]), "E": f(r["e"]), "N": f(r["n"]),
                  "aE": f(r.get("adj_e")), "aN": f(r.get("adj_n")),
                  "aAz": sc.format_dms(r["adj_azimuth"]) if r.get("adj_azimuth") is not None else "",
                  "aD": f(r.get("adj_distance"))} for r in tr["rows"]], 480), unsafe_allow_html=True)
            if "misclosure" in tr and st.button("📌 Copy adjusted points into Known points"):
                ctrl = {c["name"]: c for c in live["control"]}
                for r in tr["rows"]:
                    ctrl[r["to"]] = {"name": r["to"], "e": round(r["adj_e"], 4), "n": round(r["adj_n"], 4),
                                     "code": "Traverse (adjusted)"}
                live["control"] = list(ctrl.values())
                load_project(live)
                st.rerun()
    else:
        st.markdown(ui.empty("⟲", "No traverse legs yet. Enter them in the sidebar under 5 · Traverse."),
                    unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# ↔ Inverse
# ---------------------------------------------------------------------------

with tabs[5]:
    if R["inverses"]:
        with card("↔", "Inverse (join) results"):
            st.markdown(ui.table(
                [("From", "From"), ("To", "To"), ("D", "Distance (m)#"), ("Az", "Azimuth"),
                 ("Back", "Back azimuth"), ("dE", "ΔE#"), ("dN", "ΔN#")],
                [{"From": x["from"], "To": x["to"], "D": f(x["distance"]), "Az": sc.format_dms(x["azimuth"]),
                  "Back": sc.format_dms(x["back_azimuth"]), "dE": f(x["de"]), "dN": f(x["dn"])}
                 for x in R["inverses"]], 480), unsafe_allow_html=True)
    else:
        st.markdown(ui.empty("↔", "Add point pairs in the sidebar under 6 · Inverse."), unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# ⚠️ Checks
# ---------------------------------------------------------------------------

with tabs[6]:
    if not issues:
        st.markdown(ui.empty("✅", "No problems found. All observations computed cleanly."),
                    unsafe_allow_html=True)
    else:
        st.markdown("".join(ui.issue(i.level, i.where, i.message) for i in issues), unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# ⬇️ Export
# ---------------------------------------------------------------------------

with tabs[7]:
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", project_name or "survey").strip("_") or "survey"
    rows_all, groups_all = coord_rows()
    c1, c2 = st.columns(2)
    with c1:
        with card("📄", "Reports and tables"):
            st.download_button("📄  Survey report (HTML, print to PDF)",
                               report.build(R, project_name, COORD_COLS, rows_all, groups_all,
                                            OBS_COLS, obs_rows(), DRAW_OPTS),
                               f"{slug}_report.html", "text/html", width="stretch")
            st.download_button("📍  Coordinates (CSV / Excel)", coordinates_csv(R), f"{slug}_coordinates.csv",
                               "text/csv", width="stretch")
            st.download_button("🧮  Observations with calculations (CSV / Excel)", observations_csv(R),
                               f"{slug}_observations.csv", "text/csv", width="stretch")
    with c2:
        with card("📐", "CAD and project"):
            k1, k2 = st.columns(2)
            text_h = k1.number_input("CAD text height (m)", 0.05, 10.0, 0.5, 0.05)
            dxf_rays = k2.toggle("Include rays", False)
            st.download_button("📐  Drawing for AutoCAD (DXF)", drawing_dxf(R, text_h, dxf_rays),
                               f"{slug}.dxf", "application/dxf", width="stretch")
            st.download_button("💾  Save project (JSON)", json.dumps(live, ensure_ascii=False, indent=1),
                               f"{slug}.json", "application/json", width="stretch")
            st.caption("Reopen a saved project from the sidebar: 📁 Project → Open a saved project.")

st.markdown('<div class="foot">Survey Calculator · calculations in Python · '
            'radiation · traverse · areas · CAD export</div>', unsafe_allow_html=True)
