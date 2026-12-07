"""Kubeflow Pipeline: ingest -> features -> train, as container components.

Compile:  python kubeflow/btc_kfp_pipeline.py   -> kubeflow/btc_kfp_pipeline.yaml
The image must contain /app/src (it is the same image CI pushes).
"""

import os

from kfp import compiler, dsl

IMAGE = os.getenv("KFP_IMAGE", "docker.io/YOUR_DOCKERHUB_USER/btc-forecast-api:latest")


@dsl.container_component
def ingest_data(years: int, raw_data: dsl.Output[dsl.Dataset]):
    return dsl.ContainerSpec(
        image=IMAGE,
        command=["sh", "-c"],
        args=[
            "mkdir -p /tmp/d && cd /app/src && DATA_DIR=/tmp/d python etl_fetch.py "
            "--years $0 && mkdir -p $(dirname $1) && cp /tmp/d/btc_raw.csv $1",
            years,
            raw_data.path,
        ],
    )


@dsl.container_component
def build_features(raw_data: dsl.Input[dsl.Dataset], features: dsl.Output[dsl.Dataset]):
    return dsl.ContainerSpec(
        image=IMAGE,
        command=["sh", "-c"],
        args=[
            "mkdir -p /tmp/d && cp $0 /tmp/d/btc_raw.csv && cd /app/src && "
            "DATA_DIR=/tmp/d python -c 'import train_forecast as t; t.preprocess()' "
            "&& mkdir -p $(dirname $1) && cp /tmp/d/btc_features.csv $1",
            raw_data.path,
            features.path,
        ],
    )


@dsl.container_component
def train_model(
    features: dsl.Input[dsl.Dataset],
    model: dsl.Output[dsl.Model],
    metrics_out: dsl.Output[dsl.Artifact],
    mape_threshold: float,
):
    return dsl.ContainerSpec(
        image=IMAGE,
        command=["sh", "-c"],
        args=[
            "mkdir -p /tmp/d /tmp/m && cp $0 /tmp/d/btc_raw.csv && cd /app/src && "
            "DATA_DIR=/tmp/d MODEL_DIR=/tmp/m python train_forecast.py "
            "--mape-threshold $2 && mkdir -p $(dirname $1) $(dirname $3) && "
            "cp /tmp/m/model.joblib $1 && cp /tmp/m/metrics.json $3",
            features.path,
            model.path,
            str(mape_threshold),
            metrics_out.path,
        ],
    )


@dsl.pipeline(
    name="btc-7day-forecast", description="Ingest BTC-USD data, build features, train forecaster"
)
def btc_pipeline(years: int = 3, mape_threshold: float = 15.0):
    ingest = ingest_data(years=years)
    feats = build_features(raw_data=ingest.outputs["raw_data"])
    train_model(features=feats.outputs["features"], mape_threshold=mape_threshold)


if __name__ == "__main__":
    out = os.path.join(os.path.dirname(__file__), "btc_kfp_pipeline.yaml")
    compiler.Compiler().compile(btc_pipeline, out)
    print("compiled ->", out)
