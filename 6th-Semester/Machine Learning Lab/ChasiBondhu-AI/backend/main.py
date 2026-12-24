"""ChashiBondhu AI - climate chatbot backend (FastAPI).

Uses these files in data/:
  district_forecast.csv, district_monthly_history.csv, districts_64.geojson
      (built by build_district_map.py)
  held_out_test_results.csv   (from the notebook, for the accuracy answer)
"""
import json
import re
from pathlib import Path

import pandas as pd
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from shapely.geometry import Point, shape

DATA = Path(__file__).parent / "data"
forecast = pd.read_csv(DATA / "district_forecast.csv", parse_dates=["FORECAST_MONTH"]).rename(columns={"district": "GRID_ID"})
history = pd.read_csv(DATA / "district_monthly_history.csv").rename(columns={"district": "GRID_ID"})
test_results = pd.read_csv(DATA / "held_out_test_results.csv")

FORECAST_DATE = forecast["FORECAST_MONTH"].iloc[0]
FORECAST_MONTH_NUM = int(FORECAST_DATE.month)
FORECAST_LABEL = FORECAST_DATE.strftime("%B %Y")
GRIDS = forecast[["GRID_ID", "LAT", "LON"]].drop_duplicates().reset_index(drop=True)

# All 64 districts (built by build_district_map.py). In this file GRID_ID holds the district name.
ALIASES = {
    "chittagong": "Chattogram", "comilla": "Cumilla", "barisal": "Barishal",
    "bogra": "Bogura", "jessore": "Jashore",
    "coxs bazar": "Cox's Bazar", "cox bazar": "Cox's Bazar",
    "maulvibazar": "Moulvibazar",
    "chapainawabganj": "Chapai Nawabganj", "nawabganj": "Chapai Nawabganj",
    "netrakona": "Netrokona", "jhalakathi": "Jhalokati", "jhalokathi": "Jhalokati",
    "brahamanbaria": "Brahmanbaria", "khagrachhari": "Khagrachari",
    "sirajgonj": "Sirajganj", "panchagar": "Panchagarh",
}
NAMES = {**{d.lower(): d for d in GRIDS.GRID_ID}, **ALIASES}
SHAPES = json.loads((DATA / "districts_64.geojson").read_text(encoding="utf-8"))["features"]
POLYGONS = {f["properties"]["district"]: shape(f["geometry"]) for f in SHAPES}

VARS = {  # key: (label, forecast column, history column, unit)
    "temp": ("Average temperature", "PREDICTED_T2M", "T2M", "°C"),
    "tmax": ("Max temperature", "PREDICTED_T2M_MAX", "T2M_MAX", "°C"),
    "tmin": ("Min temperature", "PREDICTED_T2M_MIN", "T2M_MIN", "°C"),
    "rain": ("Rainfall (monthly total)", "PREDICTED_RAIN_EST_MM", "RAIN_EST_MM", "mm"),
    "humidity": ("Relative humidity", "PREDICTED_RH2M", "RH2M", "%"),
    "solar": ("Solar radiation", "PREDICTED_SOLAR", "SOLAR", "MJ/m²/day"),
}
MONTHS = ["january", "february", "march", "april", "may", "june", "july",
          "august", "september", "october", "november", "december"]

history["MO"] = history["MO"].astype(int)


# ---------- helpers ----------
def find_place(text):
    """Return (display name, lat, lon, district, 0) or None."""
    t = text.lower()
    district = None
    m = re.search(r"(\d{2}(?:\.\d+)?)\s*[, ]\s*(\d{2}(?:\.\d+)?)", t)
    if m:
        point = Point(float(m.group(2)), float(m.group(1)))
        district = next((n for n, p in POLYGONS.items() if p.covers(point)), None)
    if district is None:
        district = next((d for name, d in NAMES.items() if re.search(rf"\b{re.escape(name)}\b", t)), None)
    if district is None:
        return None
    row = GRIDS[GRIDS.GRID_ID == district].iloc[0]
    return district, row.LAT, row.LON, district, 0.0


def find_month(text):
    for i, name in enumerate(MONTHS, start=1):
        if re.search(rf"\b{name}\b", text.lower()):
            return i
    return None


def find_focus(text):
    t = text.lower()
    if re.search(r"rain|precip|monsoon|wet|dry", t): return "rain"
    if re.search(r"humid|rh2m", t): return "humidity"
    if re.search(r"solar|sun|radiation", t): return "solar"
    if re.search(r"max.*temp|hottest day|tmax", t): return "tmax"
    if re.search(r"min.*temp|tmin|cold night", t): return "tmin"
    if re.search(r"temp|hot|cold|warm|heat", t): return "temp"
    return None


def year_range(month):
    """Years of data available for a calendar month, e.g. '2001-2026'."""
    years = history.loc[history["MO"] == month, "YEAR"]
    return f"{years.min()}-{years.max()}"


def normal_for(grid_id, month):
    h = history[(history.GRID_ID == grid_id) & (history.MO == month)]
    return {k: float(h[v[2]].mean()) for k, v in VARS.items()}


def fmt(key, value):
    unit = VARS[key][3]
    return f"{value:.0f} {unit}" if key in ("rain",) else f"{value:.1f} {unit}"


def where_label(name, grid_id, dist):
    return f"{name} district"


# ---------- intents ----------
def answer_forecast(text):
    place = find_place(text)
    focus = find_focus(text)
    keys = [focus] if focus else list(VARS)
    if place is None:
        f = forecast
        lines = [f"Bangladesh summary for {FORECAST_LABEL} (mean across {len(f)} districts):"]
        values = {}
        for k in keys:
            col = VARS[k][1]
            values[k] = float(f[col].mean())
            lines.append(f"- {VARS[k][0]}: {fmt(k, values[k])} (range {fmt(k, f[col].min())} to {fmt(k, f[col].max())})")
        lines.append("Tip: add a place, e.g. 'Forecast for Dhaka'.")
        return "forecast_summary", "\n".join(lines), {"month": FORECAST_LABEL, "values": values}
    name, lat, lon, gid, dist = place
    row = forecast[forecast.GRID_ID == gid].iloc[0]
    normal = normal_for(gid, FORECAST_MONTH_NUM)
    lines = [f"Forecast for {where_label(name, gid, dist)} - {FORECAST_LABEL}:"]
    values = {}
    for k in keys:
        v = float(row[VARS[k][1]])
        values[k] = v
        diff = v - normal[k]
        sign = "+" if diff >= 0 else "-"
        lines.append(f"- {VARS[k][0]}: {fmt(k, v)}  ({year_range(FORECAST_MONTH_NUM)} {MONTHS[FORECAST_MONTH_NUM-1].title()} average {fmt(k, normal[k])}, {sign}{abs(diff):.1f})")
    lines.append("Note: ML point forecast with no uncertainty range. Ask 'how accurate is the model?' for its limits.")
    return "forecast_place", "\n".join(lines), {"place": name, "grid_id": gid, "month": FORECAST_LABEL, "values": values}


def answer_history(text):
    place = find_place(text)
    month = find_month(text)
    focus = find_focus(text)
    name, lat, lon, gid, dist = place
    normal = normal_for(gid, month)
    keys = [focus] if focus else list(VARS)
    lines = [f"Typical {MONTHS[month-1].title()} climate for {where_label(name, gid, dist)} ({year_range(month)} average):"]
    for k in keys:
        lines.append(f"- {VARS[k][0]}: {fmt(k, normal[k])}")
    return "history", "\n".join(lines), {"place": name, "grid_id": gid, "values": {k: normal[k] for k in keys}}


def answer_ranking(text):
    t = text.lower()
    focus = find_focus(text) or "temp"
    if "dry" in t or "driest" in t:
        focus, order = "rain", True
    elif re.search(r"cold|cool", t):
        order = True
    else:
        order = False
    if "humid" in t: focus = "humidity"
    col = VARS[focus][1]
    top = forecast.sort_values(col, ascending=order).head(3)
    word = "lowest" if order else "highest"
    lines = [f"Top 3 districts with the {word} predicted {VARS[focus][0].lower()} in {FORECAST_LABEL}:"]
    items = []
    for _, r in top.iterrows():
        lines.append(f"- {r.GRID_ID}: {fmt(focus, r[col])}")
        items.append({"district": r.GRID_ID, "value": float(r[col])})
    return "ranking", "\n".join(lines), {"items": items}


def answer_accuracy():
    names = {"T2M": "Avg temp", "T2M_MAX": "Max temp", "T2M_MIN": "Min temp",
             "PRECTOTCORR": "Rainfall (mm/day)", "RH2M": "Humidity", "SOLAR": "Solar"}
    sel = test_results[test_results.model.str.startswith("Selected")]
    lines = ["Held-out test results (2022-2025, next-month prediction):"]
    for _, r in sel.iterrows():
        lines.append(f"- {names[r.target]}: RMSE {r.RMSE:.2f}, R² {r.R2:.2f} ({r.model.replace('Selected: ', '')})")
    lines.append("Limits: rainfall and solar are usually the hardest to predict. "
                 "Data are 0.5° x 0.625° NASA POWER grid cells, not station readings, "
                 "and the forecast has no uncertainty range.")
    return "accuracy", "\n".join(lines), {}


HELP = ("Hi! I'm the ChashiBondhu climate assistant. Try:\n"
        "- 'Forecast for Dhaka'\n- 'Will it rain in Sylhet next month?'\n"
        "- 'Typical July rainfall in Khulna'\n- 'Which place will be coldest?'\n"
        "- 'Forecast for 23.8, 90.4'\n- 'How accurate is the model?'")


def route(message):
    t = message.lower().strip()
    place, month = find_place(t), find_month(t)
    if re.search(r"accura|rmse|metric|how good|reliab|trust|limit|error", t):
        return answer_accuracy()
    if re.search(r"which|where|top|most|wettest|driest|hottest|coldest|warmest", t) and not place:
        return answer_ranking(t)
    if place and month and re.search(r"average|typical|normal|usual|history|historical|past", t):
        return answer_history(t)
    if place or re.search(r"forecast|predict|next month|weather|rain|temp|humid|solar|hot|cold", t):
        return answer_forecast(t)
    if re.search(r"^(hi|hello|hey|help|salam|assalamu)", t) or "what can you" in t:
        return "help", HELP, {}
    return "fallback", "Sorry, I didn't catch that.\n" + HELP, {}


# ---------- API ----------
app = FastAPI(title="ChashiBondhu Climate Chatbot")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])


class ChatRequest(BaseModel):
    message: str

@app.get("/")
def root():
    return {"message": "ChashiBondhu API is running. Open /docs to test it."}

@app.get("/api/health")
def health():
    return {"status": "ok", "forecast_month": FORECAST_LABEL, "districts": len(GRIDS)}


@app.post("/api/chat")
def chat(req: ChatRequest):
    intent, reply, data = route(req.message)
    return {"reply": reply, "intent": intent, "data": data}
