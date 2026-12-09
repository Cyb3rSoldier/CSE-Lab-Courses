# ChashiBondhu AI

A climate-forecasting pipeline and chatbot for Bangladesh, built with NASA POWER data.

A machine-learning notebook forecasts next month's climate at 104 NASA grid points. A FastAPI backend serves those forecasts, and a React chatbot lets a farmer ask questions such as *"Forecast for Dhaka"* or *"Will it rain in Sylhet next month?"*.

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
├── notebooks/
│   └── ChashiBondhu_AI_corrected_model_pipeline.ipynb
├── data/
│   └── raw/Bangladesh_Climate_Master_Fixed_2001_2025.csv   # notebook input
├── backend/
│   ├── main.py                    # FastAPI app and chatbot logic
│   ├── requirements.txt
│   ├── tests/test_chat.py
│   └── data/
│       ├── next_month_grid_climate_forecast.csv   # next-month forecast, 104 grid points
│       ├── nasa_monthly_grid_clean.csv            # 2001-2025 history, used for "normal" comparison
│       ├── held_out_test_results.csv              # test metrics, used for the accuracy answer
│       └── run_summary.json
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
| Period | 2001-2025 (300 months) |
| Grid points | 104 |
| Rows | 31,200 |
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
3. When asked, upload `data/raw/Bangladesh_Climate_Master_Fixed_2001_2025.csv`.
4. The last cell downloads a zip with the processed data, the trained models (`.joblib`) and the forecast CSVs.
5. To update the chatbot, copy these files into `backend/data/`:
   - `next_month_grid_climate_forecast.csv`
   - `nasa_monthly_grid_clean.csv`
   - `held_out_test_results.csv`
   - `run_summary.json`

> The trained `.joblib` models are **not** stored in this repository. Three of them are about 190 MB each, which exceeds GitHub's file-size limit. Re-running the notebook regenerates them. The backend does not need them, because it reads the pre-computed forecast CSVs.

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
| GET | `/api/health` | Returns the forecast month and the number of grid points |
| POST | `/api/chat` | Body: `{"message": "..."}`. Returns `{"reply", "intent", "data"}` |

Example:

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Forecast for Dhaka"}'
```

### What the chatbot can answer

- **Forecast for a place:** "Forecast for Dhaka", "Will it rain in Sylhet next month?"
- **Historical climate:** typical values for a place and month, compared with the 2001-2025 normal.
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
pytest -q
```

---

## Limitations

- **Climate only.** There is no crop-yield prediction. A yield model would need verified multi-year BBS yield data and crop-specific growing-season features.
- **Place matching is approximate.** The chatbot maps city names to approximate city-centre coordinates and then to the nearest NASA grid point. These are not district polygons. The notebook has an optional step (`RUN_DISTRICT_MAPPING`) that builds district-level data from a boundary file using inverse-distance weighting over the four nearest grid points.
- **One-month horizon.** The forecast covers only the month after the last observation in the data (currently January 2026).
- **Rainfall and solar uncertainty.** These forecasts are less accurate than the temperature forecasts (see the table above).
- **Local CORS only.** The backend allows requests only from `http://localhost:5173`. Update `allow_origins` in `backend/main.py` before deploying.

## Future work

- Integrate BBS crop-yield data and build crop-specific growing-season features.
- Map NASA grid forecasts to all Bangladesh districts with real boundary polygons.
- Extend the forecast to multi-month horizons.
- Deploy the backend and frontend.

## Data source

NASA Prediction Of Worldwide Energy Resources (POWER): <https://power.larc.nasa.gov/>