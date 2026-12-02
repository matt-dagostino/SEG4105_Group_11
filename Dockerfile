# SmartRoute AI Phase 2 — Python ETL/routing demo (stdlib only)
FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    DATABASE_PATH=/data/smartroute.db \
    FIXTURES_PATH=/app/data/fixtures.json \
    FAQ_PATH=/app/data/faq_seed.json \
    HOST=0.0.0.0 \
    PORT=8080 \
    PROVIDER_MODE=mock \
    ADMIN_TOKEN=smartroute-admin-demo \
    DEMO_OPEN_CASE_READ=true

COPY src ./src
COPY data ./data
COPY scripts ./scripts
COPY tests ./tests
COPY evidence/simulation_baseline.txt ./evidence/simulation_baseline.txt

RUN mkdir -p /data /app/evidence

EXPOSE 8080

HEALTHCHECK --interval=5s --timeout=3s --start-period=5s --retries=12 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health')"

CMD ["python", "-m", "smartroute.api"]
