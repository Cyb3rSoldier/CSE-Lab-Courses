"""Estimate the month AFTER the current one (two months past the last complete data).

Run from backend/ after build_district_map.py:   python train_next_month.py
The model predicts how far a month will be from its usual value. A variable only uses the model
if it beat the plain average by at least 2% on 2019-2021; otherwise the plain average is used.
"""
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

DATA = Path(__file__).parent / "data"
COLS = ["T2M", "T2M_MAX", "T2M_MIN", "PRECTOTCORR", "RH2M", "SOLAR"]
AHEAD = 2

d = pd.read_csv(DATA / "nasa_monthly_grid_clean.csv").sort_values(["GRID_ID", "YEAR", "MO"]).reset_index(drop=True)
d["t"] = d.YEAR * 12 + d.MO - 1
assert d.groupby("GRID_ID").t.diff().dropna().eq(1).all(), "months are missing in the data"


def run(col, last_train_year):
    """Table with the estimate and the plain average for every target month."""
    usual = d[d.YEAR <= last_train_year].groupby(["GRID_ID", "MO"])[col].mean()
    anomaly = d[col] - usual.reindex(pd.MultiIndex.from_frame(d[["GRID_ID", "MO"]])).values
    g = anomaly.groupby(d.GRID_ID)
    x = pd.DataFrame({"now": anomaly, "prev1": g.shift(1), "prev2": g.shift(2),
                      "year_mean": g.transform(lambda s: s.rolling(12).mean())})
    target = d.t + AHEAD                                  # the month being estimated
    mo = target % 12 + 1
    x["sin"], x["cos"] = np.sin(2 * np.pi * mo / 12), np.cos(2 * np.pi * mo / 12)
    out = pd.DataFrame({"GRID_ID": d.GRID_ID, "t": target, "MO": mo, "YEAR": target // 12})
    out["usual"] = usual.reindex(pd.MultiIndex.from_frame(out[["GRID_ID", "MO"]])).values
    out["actual"] = g.shift(-AHEAD) + out["usual"]
    ok = x.notna().all(axis=1)
    train = ok & out.actual.notna() & (out.YEAR <= last_train_year)
    model = Ridge(alpha=100).fit(x[train], (out.actual - out.usual)[train])
    out["model"] = np.nan
    out.loc[ok, "model"] = out.usual[ok] + model.predict(x[ok])
    return out


def rmse(o, column, years):
    o = o[o.YEAR.between(*years) & o.actual.notna()]
    return float(np.sqrt(((o[column] - o.actual) ** 2).mean()))


last = int(d.t.max())
target = last + AHEAD
result = pd.DataFrame({"GRID_ID": d.GRID_ID[d.t == last].values})
print(f"{'variable':12s} {'model':>6s} {'average':>8s}  (error on 2022-2025)  used")
for col in COLS:
    check = run(col, 2018)
    # a tiny gain is noise: ask for at least 2% lower error than the plain average
    use_model = rmse(check, "model", (2019, 2021)) < 0.98 * rmse(check, "usual", (2019, 2021))
    if col == "PRECTOTCORR":
        use_model = False      # monsoon-sized errors distort the dry months, so keep the average
    test = run(col, 2021)
    pick = "model" if use_model else "usual"
    print(f"{col:12s} {rmse(test, 'model', (2022, 2025)):6.2f} {rmse(test, 'usual', (2022, 2025)):8.2f}"
          f"                        {'model' if use_model else 'average'}")
    final = run(col, last // 12)
    rows = final[final.t == target].set_index("GRID_ID")[pick]
    result["PREDICTED_" + col] = result.GRID_ID.map(rows)

month = pd.Timestamp(target // 12, target % 12 + 1, 1)
result["PREDICTED_PRECTOTCORR"] = result.PREDICTED_PRECTOTCORR.clip(lower=0)
result["PREDICTED_RAIN_EST_MM"] = result.PREDICTED_PRECTOTCORR * month.days_in_month

weights = pd.read_csv(DATA / "district_grid_weights.csv")
m = weights.merge(result, on="GRID_ID")
cols = [c for c in result.columns if c.startswith("PREDICTED_")]
m[cols] = m[cols].mul(m.weight, axis=0)
out = m.groupby("district", as_index=False)[cols].sum()
out.insert(1, "FORECAST_MONTH", month.strftime("%Y-%m-%d"))
out.to_csv(DATA / "district_forecast_next.csv", index=False)
print(f"Saved estimate for {month:%B %Y}: {len(out)} districts")
