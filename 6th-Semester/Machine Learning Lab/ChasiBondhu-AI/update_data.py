"""Append new NASA POWER months to the master CSV, using the daily API.

Run from the project folder (ChasiBondhu-AI):
    pip install requests pandas
    python update_data.py --check     # compare one grid point for 2025 with your CSV
    python update_data.py             # download all new, complete months
"""
import sys
import time
from pathlib import Path

import pandas as pd
import requests

RAW = Path("data/raw/Bangladesh_Climate_Master_Fixed_2001_2025.csv")
NEW = Path("data/raw/Bangladesh_Climate_Master_updated.csv")
URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
# NASA name -> your column name
PARAMS = {"T2M": "T2M", "T2M_MAX": "T2M_MAX", "T2M_MIN": "T2M_MIN",
          "PRECTOTCORR": "PRECTOTCORR", "RH2M": "RH2M", "ALLSKY_SFC_SW_DWN": "SOLAR"}
# monthly max/min temperature = hottest and coldest value of the month; the rest are averages
HOW = {name: "mean" for name in PARAMS.values()} | {"T2M_MAX": "max", "T2M_MIN": "min"}


def fetch(lat, lon, start, end):
    query = {"parameters": ",".join(PARAMS), "community": "AG", "latitude": lat, "longitude": lon,
             "start": f"{start:%Y%m%d}", "end": f"{end:%Y%m%d}", "format": "JSON"}
    for attempt in range(4):
        r = requests.get(URL, params=query, timeout=120)
        if r.ok:
            return r.json()["properties"]["parameter"]
        time.sleep(10 * (attempt + 1))
    r.raise_for_status()


def monthly(daily):
    d = pd.DataFrame(daily).rename(columns=PARAMS).replace(-999, float("nan"))
    d.index = pd.to_datetime(d.index, format="%Y%m%d")
    groups = d.groupby(d.index.to_period("M"))
    out = groups.agg(HOW).round(2)
    # keep a month only if every day has every value
    days = groups.count().min(axis=1)
    return out[days == out.index.days_in_month]


def main():
    raw = pd.read_csv(RAW)
    points = raw[["LAT", "LON"]].drop_duplicates().values.tolist()

    if "--check" in sys.argv:
        lat, lon = points[len(points) // 2]
        got = monthly(fetch(lat, lon, pd.Timestamp("2025-01-01"), pd.Timestamp("2025-12-31")))
        old = raw[(raw.LAT == lat) & (raw.LON == lon) & (raw.YEAR == 2025)].sort_values("MO")
        for col in HOW:
            gap = abs(got[col].values - old[col].values).max()
            print(f"{col:12s} largest difference from your CSV: {gap:.2f}")
        return

    last = raw.YEAR * 12 + raw.MO
    last_year, last_month = divmod(int(last.max()) - 1, 12)
    start = pd.Timestamp(last_year, last_month + 1, 1) + pd.offsets.MonthBegin(1)
    end = pd.Timestamp.today().normalize().replace(day=1) - pd.Timedelta(days=1)
    if start > end:
        return print("Already up to date.")

    rows = []
    for i, (lat, lon) in enumerate(points, 1):
        m = monthly(fetch(lat, lon, start, end))
        rows.append(m.assign(YEAR=m.index.year, MO=m.index.month, LAT=lat, LON=lon))
        print(f"{i}/{len(points)}", end="\r")
        time.sleep(1)                       # be gentle with the free API
    new = pd.concat(rows)[raw.columns]

    # keep only months that all grid points have
    count = new.groupby(["YEAR", "MO"]).size()
    good = count[count == len(points)].index
    new = new[new.set_index(["YEAR", "MO"]).index.isin(good)]
    pd.concat([raw, new]).to_csv(NEW, index=False)
    print(f"Added {len(good)} months: {[f'{y}-{m:02d}' for y, m in good]}\nSaved {NEW}")


if __name__ == "__main__":
    main()
