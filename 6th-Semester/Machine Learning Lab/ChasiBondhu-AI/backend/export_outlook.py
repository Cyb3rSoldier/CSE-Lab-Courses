"""Run in ChasiBondhu-AI/backend. Writes the two files the main app reads, keyed by district P-code."""
import geopandas as gpd
import pandas as pd

from build_district_map import clean_name

shapes = gpd.read_file("data/bd_districts.geojson")
codes = pd.DataFrame({"district": shapes["adm2_name"].map(clean_name),
                      "district_code": shapes["adm2_pcode"]}).drop_duplicates()

this_month = pd.read_csv("data/district_forecast.csv").drop(columns=["LAT", "LON"])
next_month = pd.read_csv("data/district_forecast_next.csv")     # from train_next_month.py
assert next_month.FORECAST_MONTH.iloc[0] > this_month.FORECAST_MONTH.iloc[0], "rerun train_next_month.py"
forecast = codes.merge(pd.concat([this_month, next_month]), on="district")
assert len(forecast) == 128, f"expected 64 districts x 2 months, got {len(forecast)} rows"
forecast.to_csv("data/district_outlook.csv", index=False)

history = pd.read_csv("data/district_monthly_history.csv")
usual = history.groupby(["district", "MO"], as_index=False)[
    ["T2M", "T2M_MAX", "T2M_MIN", "RAIN_EST_MM", "RH2M"]].mean()
codes.merge(usual, on="district").to_csv("data/district_usual.csv", index=False)
print("Saved data/district_outlook.csv and data/district_usual.csv")
