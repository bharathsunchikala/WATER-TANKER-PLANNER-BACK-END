# Local deployment

Use [the Windows quick start](../README.md) in the repository root. On Linux or macOS with Python 3.14, use the following commands.

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

The first install needs a package source or a local wheel cache. The running backend and inference pipeline work offline. Swagger UI at `/docs` loads its browser assets from a CDN. The JSON schema at `/api/v1/openapi.json` and the HTTPX walkthrough work without the UI. Start from the project root so relative SQLite paths resolve consistently.

## Settings

The defaults are sufficient. To customize, copy `.env.example` to `.env` if you have no local configuration. Set the `JALMITRA_` variables and restart. Environment values take precedence.

| Variable | Default | Meaning |
| --- | --- | --- |
| `JALMITRA_DATABASE_URL` | `sqlite:///data/jalmitra.sqlite3` | Dedicated SQLAlchemy database |
| `JALMITRA_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated frontend origins |
| `JALMITRA_SESSION_HOURS` | 12 | Fixed visitor lifetime in hours, 1–168 |
| `JALMITRA_SPIKE_FACTOR` | 2 | Ratio to typical usage |
| `JALMITRA_SIGMA` | 3 | Recent usage deviation multiplier |
| `JALMITRA_NIGHT_LITRES` | 300 | Overnight hourly threshold |
| `JALMITRA_LOSS_LITRES` | 1200 | Sudden loss threshold |

## Container

Use Docker with BuildKit. The standalone `jalmitra` stage trains CPU models during build and runs as the unprivileged planner user. A fresh named volume is initialized from the image. These commands expose the API only to the local machine.

```sh
docker build --target jalmitra -t jalmitra-api .
docker run --rm --name jalmitra -p 127.0.0.1:8000:8000 -v jalmitra-data:/srv/data jalmitra-api
```

Check `GET http://127.0.0.1:8000/api/v1/health` and open `http://127.0.0.1:8000/docs`. Stop with `docker stop jalmitra`. The volume retains synthetic data, the Joblib bundle and SQLite sessions across container replacement. When dependencies or training code change, regenerate the data and bundle inside the volume before starting the new API.

```sh
docker run --rm -v jalmitra-data:/srv/data jalmitra-api python -m scripts.generate_dataset
docker run --rm -v jalmitra-data:/srv/data jalmitra-api python -m app.ml.train_model
```

The repository's Compose and fullstack targets run the original NeeruCast service. Use the standalone stage for JalMitra. Keep a single Uvicorn worker for this SQLite demo. Stop the process before backing up the database. The first launch migrates the schema automatically. Read [database notes](database.md) before changing engines.

## Serving the portfolio

Use the frontend repository with Node 24. Run `npm ci`, then `VITE_DATA_MODE=api VITE_API_BASE_URL=/ npm run build` in a POSIX shell. Set `FRONTEND_DIR` to the absolute folder **containing** `dist` before starting Uvicorn. The JalMitra Docker image is API-only unless you mount that directory into the container. For example, add `-v /absolute/frontend/dist:/srv/frontend/dist:ro` to the run command. Test a direct refresh at `/track` and check `/api/v1/health`.

For public hosting, serve the frontend at the site root over HTTPS. Route only `/api/v1/` to the single API worker behind a rate-limited proxy with request size limits. Keep SPA fallback rules after the API route. Persist writable model and SQLite files. For separate domains, build the frontend with the HTTPS API origin in `VITE_API_BASE_URL` and list the exact frontend origin (including any port) in `JALMITRA_ORIGINS`. The default CORS allowlist is for local development. The independent `mock` build can be published without any backend.

## Limits

This is a local portfolio demo. Keep tokens out of logs and URLs. No supplier, payment processor, speech API or physical device is contacted by v1. The supplier role is simulated by a second credential issued to the same visitor. Before exposing the service publicly, add real identity and permissions, HTTPS, request limits, monitored cleanup, backups and operational review. A browser speech service may have its own network and privacy requirements.
