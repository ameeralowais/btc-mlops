"""Daily BTC ETL -> preprocess -> train/evaluate -> reload API."""

import os
import sys
from datetime import datetime, timedelta

import requests
from airflow import DAG
from airflow.exceptions import AirflowFailException
from airflow.operators.python import PythonOperator

sys.path.append(os.getenv("PYTHONPATH", "/opt/airflow/src"))

API_URL = os.getenv("API_URL", "http://btc-api:5000")
RELOAD_TOKEN = os.getenv("RELOAD_TOKEN", "")
MAPE_THRESHOLD = float(os.getenv("MAPE_THRESHOLD", "15"))


def fetch_data():
    import etl_fetch

    etl_fetch.main(["--years", "3"])


def preprocess():
    import train_forecast

    feat = train_forecast.preprocess()
    if len(feat) < 120:
        raise AirflowFailException("not enough rows after preprocessing")


def train_and_evaluate(**_):
    import train_forecast

    info = train_forecast.train(MAPE_THRESHOLD)
    if not info["passed"]:
        raise AirflowFailException(f"MAPE {info['mape']:.2f}% above threshold {MAPE_THRESHOLD}%")


def reload_api():
    r = requests.post(f"{API_URL}/reload", headers={"X-Reload-Token": RELOAD_TOKEN}, timeout=30)
    r.raise_for_status()
    print("API reloaded:", r.json())


default_args = {"owner": "mlops", "retries": 2, "retry_delay": timedelta(minutes=2)}

with DAG(
    dag_id="btc_etl_pipeline",
    description="Daily BTC-USD ETL, retraining and API reload",
    start_date=datetime(2024, 1, 1),
    schedule="@daily",
    catchup=False,
    default_args=default_args,
    tags=["btc", "mlops"],
) as dag:
    t_fetch = PythonOperator(task_id="fetch_data", python_callable=fetch_data)
    t_prep = PythonOperator(task_id="preprocess_features", python_callable=preprocess)
    t_train = PythonOperator(task_id="train_and_evaluate", python_callable=train_and_evaluate)
    t_reload = PythonOperator(task_id="reload_api", python_callable=reload_api)

    t_fetch >> t_prep >> t_train >> t_reload
