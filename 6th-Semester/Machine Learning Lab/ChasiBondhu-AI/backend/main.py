"""ChashiBondhu AI - climate chatbot backend (FastAPI).

Uses the files produced by your notebook:
  data/next_month_grid_climate_forecast.csv  (next-month forecast, 104 grid points)
  data/nasa_monthly_grid_clean.csv           (2001-2025 history, for "normal" comparison)
  data/held_out_test_results.csv             (test metrics, for the accuracy answer)
"""
import math
import re
from pathlib import Path

import pandas as pd
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

DATA = Path(__file__).parent / "data"
forecast = pd.read_csv(DATA / "next_month_grid_climate_forecast.csv", parse_dates=["FORECAST_MONTH"])
history = pd.read_csv(DATA / "nasa_monthly_grid_clean.csv")
test_results = pd.read_csv(DATA / "held_out_test_results.csv")

FORECAST_DATE = forecast["FORECAST_MONTH"].iloc[0]
FORECAST_MONTH_NUM = int(FORECAST_DATE.month)
FORECAST_LABEL = FORECAST_DATE.strftime("%B %Y")
GRIDS = forecast[["GRID_ID", "LAT", "LON"]].drop_duplicates().reset_index(drop=True)

# Approximate city centres (NOT district polygons). Replace later with the IDW district mapping.
PLACES = {
    "dhaka": (23.81, 90.41), "chattogram": (22.36, 91.78), "chittagong": (22.36, 91.78),
    "rajshahi": (24.37, 88.60), "khulna": (22.82, 89.55), "sylhet": (24.90, 91.87),
    "barishal": (22.70, 90.37), "barisal": (22.70, 90.37), "rangpur": (25.74, 89.25),
    "mymensingh": (24.75, 90.40), "cox's bazar": (21.43, 91.98), "coxs bazar": (21.43, 91.98),
    "cox bazar": (21.43, 91.98), "dinajpur": (25.63, 88.64), "bogura": (24.85, 89.37),
    "bogra": (24.85, 89.37), "jashore": (23.17, 89.21), "jessore": (23.17, 89.21),
    "comilla": (23.46, 91.18), "cumilla": (23.46, 91.18), "gazipur": (24.00, 90.43),
    "narayanganj": (23.62, 90.50), "faridpur": (23.60, 89.84), "pabna": (24.01, 89.25),
}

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
def km(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(a))


def nearest_grid(lat, lon):
    d = GRIDS.apply(lambda r: km(lat, lon, r.LAT, r.LON), axis=1)
    i = d.idxmin()
    return GRIDS.loc[i, "GRID_ID"], float(d[i])


def city_near(lat, lon):
    best = min(PLACES.items(), key=lambda kv: km(lat, lon, *kv[1]))
    return best[0].title() if km(lat, lon, *best[1]) < 60 else None


def find_place(text):
    """Return (display name, lat, lon, grid_id, distance_km) or None."""
    t = text.lower()
    m = re.search(r"grid[_\s-]?(\d{1,3})", t)
    if m:
        gid = f"GRID_{int(m.group(1)):03d}"
        row = GRIDS[GRIDS.GRID_ID == gid]
        if not row.empty:
            r = row.iloc[0]
            return gid, r.LAT, r.LON, gid, 0.0
    m = re.search(r"(-?\d{2}\.\d+|\d{2})\s*[, ]\s*(-?\d{2}\.\d+|\d{2})", t)
    if m:
        lat, lon = float(m.group(1)), float(m.group(2))
        if 20 <= lat <= 27 and 88 <= lon <= 93:
            gid, dist = nearest_grid(lat, lon)
            return f"({lat}, {lon})", lat, lon, gid, dist
    for name, (lat, lon) in PLACES.items():
        if re.search(rf"\b{re.escape(name)}\b", t):
            gid, dist = nearest_grid(lat, lon)
            return name.title(), lat, lon, gid, dist
    return None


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


def normal_for(grid_id, month):
    h = history[(history.GRID_ID == grid_id) & (history.MO == month)]
    return {k: float(h[v[2]].mean()) for k, v in VARS.items()}


def fmt(key, value):
    unit = VARS[key][3]
    return f"{value:.0f} {unit}" if key in ("rain",) else f"{value:.1f} {unit}"


def where_label(name, grid_id, dist):
    if grid_id == name:
        return f"{grid_id}"
    return f"{name} (nearest NASA grid {grid_id}, {dist:.0f} km away)"


# ---------- intents ----------
def answer_forecast(text):
    place = find_place(text)
    focus = find_focus(text)
    keys = [focus] if focus else list(VARS)
    if place is None:
        f = forecast
        lines = [f"Bangladesh-box summary for {FORECAST_LABEL} (mean across {len(f)} NASA grid points):"]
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
        lines.append(f"- {VARS[k][0]}: {fmt(k, v)}  (2001-2025 {MONTHS[FORECAST_MONTH_NUM-1].title()} average {fmt(k, normal[k])}, {sign}{abs(diff):.1f})")
    lines.append("Note: ML point forecast with no uncertainty range. Ask 'how accurate is the model?' for its limits.")
    return "forecast_place", "\n".join(lines), {"place": name, "grid_id": gid, "month": FORECAST_LABEL, "values": values}


def answer_history(text):
    place = find_place(text)
    month = find_month(text)
    focus = find_focus(text)
    name, lat, lon, gid, dist = place
    normal = normal_for(gid, month)
    keys = [focus] if focus else list(VARS)
    lines = [f"Typical {MONTHS[month-1].title()} climate for {where_label(name, gid, dist)} (2001-2025 average):"]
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
    lines = [f"Top 3 grid points with the {word} predicted {VARS[focus][0].lower()} in {FORECAST_LABEL}:"]
    items = []
    for _, r in top.iterrows():
        city = city_near(r.LAT, r.LON)
        near = f", near {city}" if city else ""
        lines.append(f"- {r.GRID_ID} ({r.LAT}, {r.LON}{near}): {fmt(focus, r[col])}")
        items.append({"grid_id": r.GRID_ID, "lat": float(r.LAT), "lon": float(r.LON), "value": float(r[col])})
    lines.append("Note: the NASA grid is a rectangle, so some points lie outside Bangladesh.")
    return "ranking", "\n".join(lines), {"items": items}


def answer_accuracy():
    names = {"T2M": "Avg temp", "T2M_MAX": "Max temp", "T2M_MIN": "Min temp",
             "PRECTOTCORR": "Rainfall (mm/day)", "RH2M": "Humidity", "SOLAR": "Solar"}
    sel = test_results[test_results.model.str.startswith("Selected")]
    lines = ["Held-out test results (2022-2025, next-month prediction):"]
    for _, r in sel.iterrows():
        lines.append(f"- {names[r.target]}: RMSE {r.RMSE:.2f}, R² {r.R2:.2f} ({r.model.replace('Selected: ', '')})")
    lines.append("Limits: a plain 2001-2021 monthly-average baseline scored about as well or better on 5 of 6 variables "
                 "(only humidity clearly beat it). Rainfall and solar are the weakest. "
                 "Data are 0.5° NASA POWER grid cells, not station readings, and the forecast has no uncertainty range.")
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
    return {"status": "ok", "forecast_month": FORECAST_LABEL, "grid_points": len(GRIDS)}


@app.post("/api/chat")
def chat(req: ChatRequest):
    intent, reply, data = route(req.message)
    return {"reply": reply, "intent": intent, "data": data}
