"""Map the NASA POWER grid to all 64 districts by polygon/grid-cell overlap area.

1. Save an official district (ADM2) boundary file as data/bd_districts.geojson
2. Run from backend/:  python build_district_map.py
"""
import re
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry import box

DATA = Path(__file__).parent / "data"
EQUAL_AREA = "EPSG:6933"
HALF_LAT, HALF_LON = 0.25, 0.3125   # grid spacing is 0.5 x 0.625 degrees
NAME_COLUMNS = ["shapeName", "adm2_name", "ADM2_EN", "adm2_en", "district_name"]
RENAME = {"chittagong": "Chattogram", "comilla": "Cumilla", "barisal": "Barishal",
          "bogra": "Bogura", "jessore": "Jashore", "nawabganj": "Chapai Nawabganj",
          "chapainababganj": "Chapai Nawabganj", "netrakona": "Netrokona",
          "brahamanbaria": "Brahmanbaria", "maulvibazar": "Moulvibazar",
          "jhalakathi": "Jhalokati", "sirajgonj": "Sirajganj"}


def clean_name(name):
    name = re.sub(r"\s+(district|zila)$", "", str(name).strip(), flags=re.I)
    return RENAME.get(re.sub(r"[^a-z]", "", name.lower()), name)


# 1. District polygons
shapes = gpd.read_file(DATA / "bd_districts.geojson")
column = next((c for c in NAME_COLUMNS if c in shapes.columns), None)
assert column, f"add your name column to NAME_COLUMNS: {list(shapes.columns)}"
shapes = shapes[shapes[column].fillna("").str.strip() != ""].copy()
shapes["district"] = shapes[column].map(clean_name)
shapes["geometry"] = shapes.geometry.make_valid()
districts = shapes.dissolve(by="district", as_index=False)[["district", "geometry"]]
assert len(districts) == 64, f"expected 64 districts, got {len(districts)}"

# 2. Turn each grid point into a rectangular cell
forecast = pd.read_csv(DATA / "next_month_grid_climate_forecast.csv")
history = pd.read_csv(DATA / "nasa_monthly_grid_clean.csv")
cells = gpd.GeoDataFrame(
    forecast[["GRID_ID"]],
    geometry=[box(x - HALF_LON, y - HALF_LAT, x + HALF_LON, y + HALF_LAT)
              for x, y in zip(forecast.LON, forecast.LAT)],
    crs="EPSG:4326",
)

# 3. Weight = share of the district's area that falls in each cell
d = districts.to_crs(EQUAL_AREA)
parts = gpd.overlay(d, cells.to_crs(EQUAL_AREA), how="intersection")
parts["area"] = parts.area
total = parts.groupby("district")["area"].sum()
coverage = total / d.set_index("district").area
assert len(total) == 64 and coverage.min() > 0.99, coverage.sort_values().head()
parts["weight"] = parts["area"] / parts["district"].map(total)
weights = parts[["district", "GRID_ID", "weight"]]
weights.to_csv(DATA / "district_grid_weights.csv", index=False)


def to_district(table, value_cols, keys):
    m = weights.merge(table, on="GRID_ID")
    m[value_cols] = m[value_cols].mul(m["weight"], axis=0)
    return m.groupby(["district"] + keys, as_index=False)[value_cols].sum()


# 4. District forecast and 2001-2025 history
pred = [c for c in forecast.columns if c.startswith("PREDICTED_")]
out = to_district(forecast, pred, ["FORECAST_MONTH"])
points = districts.geometry.representative_point()   # always inside the polygon
out = out.merge(pd.DataFrame({"district": districts.district, "LAT": points.y, "LON": points.x}))
out.to_csv(DATA / "district_forecast.csv", index=False)

obs = ["T2M", "T2M_MAX", "T2M_MIN", "PRECTOTCORR", "RH2M", "SOLAR", "RAIN_EST_MM"]
to_district(history, obs, ["YEAR", "MO"]).to_csv(DATA / "district_monthly_history.csv", index=False)

# 5. Lighter boundary file for a web map
web = districts.copy()
web["geometry"] = web.geometry.simplify(0.005)
web.to_file(DATA / "districts_64.geojson", driver="GeoJSON")

print(f"{len(out)} districts, {len(weights)} district-cell links, min coverage {coverage.min():.3f}")
