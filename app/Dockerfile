# Build from the repo root:  docker build -f app/Dockerfile -t btc-forecast-api .
# ---------- Stage 1: build wheels ----------
FROM python:3.10-slim AS builder
WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
 && pip wheel --no-cache-dir --wheel-dir /wheels -r requirements.txt

# ---------- Stage 2: runtime ----------
FROM python:3.10-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    MODEL_DIR=/app/models DATA_DIR=/app/data PORT=5000
WORKDIR /app
COPY --from=builder /wheels /wheels
COPY requirements.txt .
RUN pip install --no-cache-dir --no-index --find-links=/wheels -r requirements.txt \
 && rm -rf /wheels
# non-root user
RUN useradd --create-home --uid 10001 appuser \
 && mkdir -p /app/models /app/data && chown -R appuser /app
COPY --chown=appuser src/ ./src/
COPY --chown=appuser app/app.py ./app.py
# ship a bootstrap model so the pod works before the first Airflow run
COPY --chown=appuser models/ ./models-seed/
COPY --chown=appuser app/entrypoint.sh ./entrypoint.sh
RUN chmod +x entrypoint.sh
USER appuser
EXPOSE 5000
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s \
  CMD python -c "import urllib.request as u;u.urlopen('http://127.0.0.1:5000/health')" || exit 1
ENTRYPOINT ["./entrypoint.sh"]
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--timeout", "60", "app:app"]
