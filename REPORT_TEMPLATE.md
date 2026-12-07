# Assignment 3 — Production MLOps Pipeline for 7-Day BTC Forecasting
Name / Roll No: ______  ·  GitHub: ______  ·  Docker Hub: ______

## 1. Architecture
(Paste the architecture diagram from README; 3–4 sentences: data flow, retraining, serving, scaling.)

## 2. Part A — Flask API
- Model & features (GradientBoosting, lag returns, MA7/MA30, volatility; recursive 7-day forecast).
- Endpoints `/health`, `/predict`, `/metrics` (+ `/reload`). Validation: 400 for bad payload, 503 no model, 500 internal.
- 📸 `pytest -v` output · 📸 curl `/health`, `/predict`, `/metrics`.
- Metrics table: MAE ____ RMSE ____ MAPE ____ (from `/metrics`).

## 3. Part B — Docker & CI/CD
- Multi-stage build, python:3.10-slim, non-root uid 10001, healthcheck.
- 📸 `docker build` output & `docker images` size · 📸 `docker compose ps`.
- 📸 GitHub Actions green run (lint + test + push) · 📸 Docker Hub tags `<sha>` and `latest`.

## 4. Part C — Airflow & Kubeflow
- DAG: fetch_data → preprocess_features → train_and_evaluate (threshold gate) → reload_api.
- 📸 Airflow Graph view (all green) · 📸 task log of train_and_evaluate.
- KFP: 3 container components, compiled `btc_kfp_pipeline.yaml` (📸 compile output).

## 5. Part D — Kubernetes
- 📸 `kubectl get pods,svc,hpa,ingress,pvc` · 📸 `kubectl describe deploy` (probes, resources).
- ConfigMap/Secret as env vars; PVC at /app/models; Ingress host btc-forecast.local.
- HPA load test: tool, users, duration · 📸 `kubectl get hpa --watch` (replicas 2 → N) · load-tool summary (RPS, p95).
- Analysis: CPU vs 60 % target, time to scale up/down, any bottleneck.

## 6. Part E — Verification
- E1 chaos: 📸 pod deleted → new pod Running; observed recovery time ____ s; no failed requests?
- E2 end-to-end: manual DAG trigger → new model_version → CI green → live `curl http://btc-forecast.local/predict` 📸.

## 7. Conclusions & limitations
(Short-term price forecasting is inherently noisy; MAPE on 7-day window is a weak estimate; RWO PVC limits multi-node; demo secrets.)
