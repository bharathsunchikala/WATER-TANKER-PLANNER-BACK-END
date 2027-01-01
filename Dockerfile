FROM python:3.14-slim AS api
WORKDIR /srv
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ app/
ENV FRONTEND_DIR=/srv/frontend
RUN useradd --system planner
USER planner
# No access log, because it would keep the visitors' addresses and the residents' private links.
# Only Caddy can reach this port, and it always sends the visitor's real address.
CMD ["uvicorn", "app.api:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--proxy-headers", "--forwarded-allow-ips", "*"]

# Compose supplies the sibling project as a separate build context.
FROM node:24-slim AS website
WORKDIR /frontend
COPY --from=frontend /package.json /package-lock.json ./
RUN npm ci
COPY --from=frontend /src ./src
COPY --from=frontend /public ./public
COPY --from=frontend /index.html /tsconfig.json /vite.config.ts ./
RUN VITE_DATA_MODE=legacy VITE_API_BASE_URL=/ npm run build

FROM api AS fullstack
COPY --from=website /frontend/dist /srv/frontend/dist

# Default standalone JalMitra image. Legacy Compose targets remain independent.
FROM api AS jalmitra
COPY scripts/ scripts/
COPY migrations/ migrations/
COPY alembic.ini ./
USER root
RUN mkdir /srv/data && chown planner /srv/data
USER planner
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
RUN python -m app.ml.train_model
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
