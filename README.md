# Survey Calculator

A Streamlit web app for radiation (side-shot) surveys: enter stations and field
readings, and it computes coordinates, draws the plan, works out areas (m², ft²,
marla, kanal, acre), adjusts traverses and exports CSV, DXF and a printable report.

## Run on your computer

```
pip install -r requirements.txt
streamlit run app.py
```

## Deploy on Streamlit Community Cloud

1. Push this folder to a GitHub repository.
2. At share.streamlit.io choose **New app**, pick the repository, and set the
   main file to `app.py` (Python 3.12 or newer).

## Files

| File | What it does |
|---|---|
| `app.py` | The web page: sidebar data entry, result tabs, downloads |
| `ui.py` | Visual design: styling, header, cards, tables |
| `drawing.py` | The plan drawing (Plotly) |
| `report.py` | Printable HTML report |
| `surveycalc.py` | All survey maths (no UI code, reusable anywhere) |
| `exports.py` | CSV and DXF (AutoCAD) export |
| `sample_project.json` | The H / I / J field sheet as a sample project |
| `tests/` | Checks the maths against the field sheet values |

## How the calculation works

For each observation from a station with coordinates (E₀, N₀):

- Azimuth = horizontal reading − orientation correction
- Horizontal distance = slope distance × sin(zenith), when a vertical angle is given
- Departure ΔE = HD × sin(Azimuth), Latitude ΔN = HD × cos(Azimuth)
- E = E₀ + ΔE, N = N₀ + ΔN

The orientation correction is 0 (`north`), typed directly (`correction`), or
worked out from a reading on a known backsight point (`backsight`).
