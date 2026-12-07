# BTC-USD 7-Day Forecast — Production MLOps Pipeline

Flask API · Docker · GitHub Actions · Airflow · Kubeflow · Kubernetes

```
yfinance ──► Airflow DAG (fetch → features → train/eval → reload) ──► shared model volume/PVC
                                                                         │
GitHub push ─► Actions (flake8, black, pytest) ─► Docker Hub ─► K8s: Ingress ─► Service ─► 3 pods (HPA 2–8)
```

Model: GradientBoosting on lagged log-returns + MA7/MA30 + 7/30-day volatility, recursive 7-day forecast.
Validation: last 7 days held out; MAE / RMSE / MAPE saved to `models/metrics.json`; model is only registered if MAPE ≤ threshold (default 15 %).

## 0. Replace placeholders
- `YOUR_DOCKERHUB_USER` in `kubeflow/btc_kfp_pipeline.py` (or set env `KFP_IMAGE`).
- GitHub repo secrets: `DOCKER_USERNAME`, `DOCKER_PASSWORD` (Docker Hub access token).

## 1. Local run + tests (Part A)
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cd src && python etl_fetch.py --years 3 && python train_forecast.py && cd ..   # real data -> models/model.joblib
pytest -v                                    # unit tests (use synthetic data, no network)
cd app && MODEL_DIR=../models gunicorn --bind 0.0.0.0:5000 app:app
curl localhost:5000/health
curl -X POST localhost:5000/predict -H 'Content-Type: application/json' -d '{"forecast_days":7}'
curl localhost:5000/metrics
```
Step "etl_fetch/train" must be done **before** `docker build` so a bootstrap model is baked into the image.

## 2. Docker + Compose (Part B)
```bash
docker build -f app/Dockerfile -t btc-forecast-api .      # screenshot the build output
docker compose up --build                                 # API :5000, Airflow UI :8080 (admin/admin)
```

## 3. Airflow (Part C1) — screenshot the Graph view
Open http://localhost:8080 → DAG `btc_etl_pipeline` → Trigger. After success, `curl localhost:5000/health` shows a new `model_version` (the DAG calls `POST /reload`).

## 4. Kubeflow (Part C2)
```bash
pip install kfp
KFP_IMAGE=docker.io/<user>/btc-forecast-api:latest python kubeflow/btc_kfp_pipeline.py
```
`kubeflow/btc_kfp_pipeline.yaml` is already compiled (upload it in a KFP UI if you have one; compiling is what the assignment requires).

## 5. GitHub Actions (B3/B4)
```bash
git init && git add . && git commit -m "BTC MLOps pipeline" && git branch -M main
git remote add origin https://github.com/<you>/<repo>.git && git push -u origin main
```
Add the two secrets first. Screenshot the green run and the image tags (`<sha>`, `latest`) on Docker Hub; make the repo public.

## 6. Kubernetes on Minikube (Part D)
```bash
minikube start --cpus=4 --memory=4096
minikube addons enable ingress
minikube addons enable metrics-server          # required for HPA

# image: either load the local build ...
minikube image load btc-forecast-api:latest
# ... or edit k8s/deployment.yaml to docker.io/<user>/btc-forecast-api:latest

kubectl apply -f k8s/configmap-secret.yaml -f k8s/pvc.yaml -f k8s/deployment.yaml \
              -f k8s/service.yaml -f k8s/hpa.yaml -f k8s/ingress.yaml
kubectl get pods,svc,hpa,ingress,pvc           # screenshot
kubectl rollout status deploy/btc-forecast-api

# Ingress: add host entry (Linux/macOS) then test
echo "$(minikube ip) btc-forecast.local" | sudo tee -a /etc/hosts
curl http://btc-forecast.local/health
curl -X POST http://btc-forecast.local/predict -H 'Content-Type: application/json' -d '{}'
# macOS/Windows docker driver: run `minikube tunnel` and use 127.0.0.1 in hosts, or `minikube service btc-forecast-nodeport --url`
```

### HPA load test (D5)
```bash
kubectl get hpa --watch                                   # terminal 1 (screenshot)
pip install locust
locust -f loadtest/locustfile.py --headless -u 200 -r 20 -t 3m --host http://btc-forecast.local   # terminal 2
# or: wrk -t4 -c100 -d120s -s post.lua http://btc-forecast.local/predict
```
Note: Deployment says 3 replicas; the HPA (min 2) may scale it down to 2 when idle — that is expected, mention it in the report.

### Chaos test (E1)
```bash
kubectl get pods -w &
kubectl delete pod $(kubectl get pods -l app=btc-forecast-api -o name | head -1)
```
A replacement pod appears within seconds; service stays up (curl in a loop to show no downtime).

### Airflow → K8s reload note
Compose Airflow reloads the compose API. For E2 on K8s, either (a) point `API_URL` at `http://btc-forecast.local` / the NodePort, or (b) show the model updating via `kubectl rollout restart deploy/btc-forecast-api` after copying the model into the PVC. State which you did in the report.

## 7. Report (E3)
Fill `REPORT_TEMPLATE.md` (4–6 pages), paste screenshots, export to PDF.

## Layout
`app/` Flask + Dockerfile · `src/` ETL + training · `dags/` Airflow · `kubeflow/` KFP · `k8s/` manifests · `.github/workflows/ci_cd.yml` · `docker-compose.yml` · `loadtest/` · `tests/`
