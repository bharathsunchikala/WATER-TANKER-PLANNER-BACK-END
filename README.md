# JalMitra AI

A local FastAPI backend for a fictional Hyderabad apartment. Compare a trained hourly demand forecast with a fixed interview scenario, investigate unusual usage and walk a tanker order through delivery. All readings, prices, suppliers, users and orders are simulated. No API keys, cloud services, payments, hardware or GPU are needed.

[API and examples](docs/api.md) · [Frontend handoff](docs/frontend.md) · [OpenAPI 3.1](docs/openapi.v1.json) · [Database](docs/database.md) · [ML and synthetic data](docs/ml.md) · [Deployment](docs/deployment.md)

## Start on Windows

From the backend directory in PowerShell, use Python 3.14. Skip the first command if the virtual environment already exists.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

First startup generates missing data, trains missing models and migrates SQLite. Allow time for training. Subsequent runs load the local Joblib bundle. Configuration is optional. See [.env.example](.env.example) for the `JALMITRA_` variables.

Open [Swagger](http://127.0.0.1:8000/docs) or [health](http://127.0.0.1:8000/api/v1/health). Base URL is `http://127.0.0.1:8000/api/v1`. In another PowerShell window, run the end-to-end HTTP demo with two automatic hourly consumption steps.

```powershell
.\.venv\Scripts\python.exe -m scripts.demo --steps 2 --interval 1
```

## Interview walkthrough

1. In Swagger, execute `POST /api/v1/demo/session`. Click **Authorize** and paste only the returned `session_token`. Keep `supplier_token` to simulate dispatch. Every visitor gets a private Demo Heights in Madhapur with 50 flats, 200 residents and an ₹1,800 budget.
2. Open `GET /home` under v1. The 20,000 L tank holds 5,000 L. At 500 L/h, subtracting 1,000 L of reserve leaves eight hours. Total depletion takes ten hours if no water arrives.
3. Try `POST /nlp/interpret` with `{"text":"ట్యాంకర్ బుక్ చేయండి"}`. Review the suggested action. The endpoint cannot order or modify anything.
4. Execute `POST /recommendations`. Supplier B is cheapest at ₹1,200 but takes ten hours. A takes three hours and costs ₹1,500. C takes two hours and costs ₹1,700. A wins and the booking window closes in five hours. Quotes expire in ten real minutes.
5. Confirm the selected quote using `POST /bookings` and a new `Idempotency-Key`. Accept as the supplier and advance delivery using the [request examples](docs/api.md). Water rises to 10,000 L. Check the order history and analytics. Alternatively, reject the pending order and refresh the offer to see C.
6. Compare `GET /predictions` with `GET /predictions?mode=demo`. To use ML in planning, send `{"scenario":"normal","mode":"ml"}` to `POST /simulator/update`. Try `{"scenario":"leakage","hours":2}` and inspect `GET /anomalies`. Reset rotates both tokens.

## Measured results

Gradient boosting had the lowest validation MAE among four candidates. The chronological test set gave **54.35 L MAE**, **95.70 L RMSE** and **0.8535 R²** for one-hour forecasts. On 30 held-out synthetic commands, the intent classifier scored **25/30** and the rules scored **26/30**. [Full report](data/metrics.json). These results describe synthetic examples only.

## Reproduce and check

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m scripts.generate_dataset
& $python -m app.ml.train_model
& $python -m app.ml.evaluate_model
& $python -m alembic upgrade head
& $python -m alembic check
& $python -m scripts.export_openapi
& $python -m pytest -q tests/test_jalmitra.py tests/test_jalmitra_ml.py
& $python -m pytest -q
```

The v1 suite runs on temporary SQLite databases. Legacy PostgreSQL tests skip without `TEST_DATABASE_URL`. Point that variable only at a disposable database ending in `test` because those fixtures recreate its public schema.

## Repository map

| Location | Purpose |
| --- | --- |
| `app/main.py`, `app/api_v1/`, `app/schemas/` | Application lifecycle, authentication dependencies, HTTP routes and validation |
| `app/services/` | Recommendations, booking transitions, simulation, anomalies and multilingual replies |
| `app/db/`, `app/models/`, `app/repositories/`, `migrations/` | SQLAlchemy sessions, stored records, scoped queries and Alembic |
| `app/ml/`, `scripts/`, `data/` | Features, training, inference, synthetic examples and metrics |

The existing [NeeruCast project](NEERUCAST.md) retains its original entry point, Docker Compose targets and PostgreSQL schema. JalMitra mounts its local browser demo routes with external integrations disabled. The sibling website uses v1 for JalMitra when built with `VITE_DATA_MODE=api`. See the [integration guide](docs/frontend.md) for mock, connected and legacy modes.
