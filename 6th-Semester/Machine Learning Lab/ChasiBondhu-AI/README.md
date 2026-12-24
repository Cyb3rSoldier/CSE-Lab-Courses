# ChashiBondhu AI

A climate-forecasting pipeline and chatbot for Bangladesh, built with NASA POWER data.

A machine-learning notebook forecasts next month's climate at 104 NASA grid points. The forecasts are mapped to all 64 districts, a FastAPI backend serves them, and a React chatbot lets a farmer ask questions such as *"Forecast for Dhaka"* or *"Will it rain in Sylhet next month?"*.

> **Scope:** This project forecasts **climate parameters only**. It does **not** predict crop yield. No BBS yield data is used.

---

## How it works

```
NASA POWER monthly CSV (2001-2025, 104 grid points)
        |
        v
notebooks/ChashiBondhu_AI_corrected_model_pipeline.ipynb   (Google Colab)
   validate -> clean -> seasonal features -> ML dataset -> train/select/test -> forecast
        |
        v   CSV outputs
backend/data/*.csv  --->  FastAPI backend (backend/main.py)  --->  React + Vite chatbot (frontend/)
```

## Repository structure

```
chashibondhu-ai/
├── README.md
├── update_data.py                 # downloads new NASA POWER months
├── notebooks/
│   └── ChashiBondhu_AI_corrected_model_pipeline.ipynb
├── data/
│   └── raw/Bangladesh_Climate_Master_Fixed_2001_2025.csv   # notebook input
├── backend/
│   ├── main.py                    # FastAPI app and chatbot logic
│   ├── build_district_map.py      # grid to 64 districts
│   ├── requirements.txt
│   ├── tests/test_chat.py
│   └── data/
│       ├── next_month_grid_climate_forecast.csv   # next-month forecast, 104 grid points
│       ├── nasa_monthly_grid_clean.csv            # 2001-2025 history, used for "normal" comparison
│       ├── held_out_test_results.csv              # test metrics, used for the accuracy answer
│       ├── run_summary.json
│       └── district_*.csv, districts_64.geojson   # built by build_district_map.py
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js
    └── src/ (main.jsx, App.jsx, App.css)
```

---

## Dataset

| Item | Value |
|---|---|
| Source | NASA POWER monthly data |
| Period | 2001-2025, extended monthly with `update_data.py` |
| Grid points | 104 |
| Rows | 104 per month (31,200 for 2001-2025) |
| Variables | `T2M`, `T2M_MAX`, `T2M_MIN` (°C), `PRECTOTCORR` (mm/day), `RH2M` (%), `SOLAR` |

`PRECTOTCORR` is a monthly mean of the daily precipitation rate. The notebook derives `RAIN_EST_MM` (monthly total) by multiplying it by the number of days in the month.

## ML pipeline

- **Task:** For each grid point, predict the **next month's** six climate variables.
- **Features:**
  - latitude and longitude
  - month sine/cosine
  - lag 1, 2, 3 and 12 months
  - 3-month rolling mean
- **Seasonal features:** Kharif-1 (Mar-Jun), Kharif-2 (Jul-Oct), Rabi (Nov-Feb).
- **Models compared:** Ridge, Random Forest, HistGradientBoosting.
- **Split (chronological, by target month):**

  | Period | Target years |
  |---|---|
  | Train | up to 2018 |
  | Validation | 2019-2021 |
  | Test | 2022-2025 |

- **Selection:** The lowest validation RMSE per target wins. The winner is refit on train + validation and evaluated once on the held-out test period.
- **Baseline:** Persistence (next month = last observed month).

### Held-out test results (2022-2025)

| Target | Selected model | RMSE | MAE | R² | Persistence RMSE |
|---|---|---|---|---|---|
| T2M | HistGradientBoosting | 0.82 | 0.59 | 0.965 | 4.70 |
| T2M_MAX | HistGradientBoosting | 1.52 | 1.08 | 0.889 | 4.94 |
| T2M_MIN | HistGradientBoosting | 1.09 | 0.83 | 0.972 | 6.03 |
| PRECTOTCORR | RandomForest | 6.21 | 3.58 | 0.607 | 10.82 |
| RH2M | RandomForest | 4.17 | 2.85 | 0.865 | 12.38 |
| SOLAR | RandomForest | 1.57 | 1.20 | 0.659 | 3.52 |

All selected models beat the persistence baseline. Temperature is forecast most accurately. Rainfall and solar radiation are harder (R² of about 0.6-0.7), so treat their forecasts with more caution.

---

## Run the notebook

The notebook is written for **Google Colab**, because it uses `google.colab.files`.

1. Open `notebooks/ChashiBondhu_AI_corrected_model_pipeline.ipynb` in Colab.
2. Run all cells from top to bottom.
3. When asked, upload the latest master CSV from `data/raw/`.
4. The last cell downloads a zip with the processed data, the trained models (`.joblib`) and the forecast CSVs.
5. To update the chatbot, copy these files into `backend/data/`:
   - `next_month_grid_climate_forecast.csv`
   - `nasa_monthly_grid_clean.csv`
   - `held_out_test_results.csv`
   - `run_summary.json`

> The trained `.joblib` models are **not** stored in this repository. Three of them are about 190 MB each, which exceeds GitHub's file-size limit. Re-running the notebook regenerates them. The backend does not need them, because it reads the pre-computed forecast CSVs.

## Update the climate data (monthly)

```bash
pip install requests pandas
python update_data.py --check   # compares 2025 for one grid point
python update_data.py           # adds new complete months
```

Run the notebook on `data/raw/Bangladesh_Climate_Master_updated.csv`, then copy the four output files into `backend/data/`.
### Next month's estimate

After building the district files, run this from `backend/`:

```bash
pip install scikit-learn
python train_next_month.py
```

`python train_next_month.py` estimates the following month.

## District mapping

Download the level 2 (district) GeoJSON from [HDX COD-AB Bangladesh](https://data.humdata.org/dataset/cod-ab-bgd), save it as `backend/data/bd_districts.geojson`, then:

```bash
cd backend
pip install geopandas
python build_district_map.py
```

Each district value is the average of the grid cells it overlaps, weighted by overlap area.

## Run the backend

Requires Python 3.9+.

```bash
cd backend
python -m venv venv
venv\Scripts\activate            # Windows  (Linux/Mac: source venv/bin/activate)
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

- Health check: <http://localhost:8000/api/health>
- Interactive API docs: <http://localhost:8000/docs>

### API

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Confirms the API is running |
| GET | `/api/health` | Returns the forecast month and the number of districts |
| POST | `/api/chat` | Body: `{"message": "..."}`. Returns `{"reply", "intent", "data"}` |

Example:

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Forecast for Dhaka"}'
```

### What the chatbot can answer

- **Forecast for a place:** "Forecast for Dhaka", "Will it rain in Sylhet next month?"
- **Historical climate:** typical values for a place and month, compared with the average of the available years.
- **Rankings:** which places are hottest, wettest and so on.
- **Model accuracy:** how reliable the forecasts are, from the held-out test results.
- **Help:** type "help" to see the options.

## Run the frontend

Requires Node.js 18+.

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. Vite proxies `/api` to the backend on port 8000, so start the backend first.

## Tests

```bash
cd backend
pip install pytest httpx
python -m pytest -q
```

---

## Limitations

- **Not a weather forecast.** Values are monthly estimates, one month ahead.
- **A plain monthly average is often as accurate.** On 2022-2025 data it did better than the model on 5 of 6 variables; only humidity was clearly better with the model.
- **Coarse grid.** Cells are 0.5° x 0.625°, so neighbouring districts get similar values.
- **No crop prediction yet.**
- **Local CORS only.** Update `allow_origins` in `backend/main.py` before deploying.

## Future work

- Integrate BBS crop-yield data and build crop-specific growing-season features.
- Extend the forecast to multi-month horizons.
- Deploy the backend and frontend.

## Data source

NASA Prediction Of Worldwide Energy Resources (POWER): <https://power.larc.nasa.gov/>

District boundaries: BBS / OCHA COD-AB, via HDX.
