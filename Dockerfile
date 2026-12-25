FROM node:24-bookworm-slim AS ui
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.14-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 STOCKGUARD_ENV=production \
    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PORT=8000
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 ca-certificates \
    && rm -rf /var/lib/apt/lists/* && useradd --create-home merchant
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ ./src/
COPY scripts/migrate.py ./scripts/migrate.py
COPY --from=ui /build/dist/ ./frontend/dist/
RUN mkdir -p models && chown merchant:merchant models
USER merchant
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=8s --start-period=60s --retries=3 CMD python -c "import os,urllib.request,urllib.parse; site=os.environ['PUBLIC_ORIGIN']; url='http://127.0.0.1:'+os.environ['PORT']+'/api/v1/health'; urllib.request.urlopen(urllib.request.Request(url,headers={'Host':urllib.parse.urlsplit(site).netloc}),timeout=6)"
CMD ["sh","-ec","python -m scripts.migrate && exec python -m uvicorn src.api.web:app --host 0.0.0.0 --port \"$PORT\" --no-access-log --limit-concurrency 32"]
