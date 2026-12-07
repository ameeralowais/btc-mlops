import importlib

import pytest


@pytest.fixture(scope="session")
def trained_dir(tmp_path_factory):
    d = tmp_path_factory.mktemp("work")
    import os

    os.environ["DATA_DIR"] = str(d / "data")
    os.environ["MODEL_DIR"] = str(d / "models")
    import common

    importlib.reload(common)
    import etl_fetch

    importlib.reload(etl_fetch)
    import train_forecast

    importlib.reload(train_forecast)
    etl_fetch.main(["--synthetic"])
    info = train_forecast.train(mape_threshold=1000)
    assert info["passed"]
    return d


@pytest.fixture()
def client(trained_dir):
    import app as appmod

    importlib.reload(appmod)
    appmod.app.testing = True
    return appmod.app.test_client()


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    j = r.get_json()
    assert j["status"] == "ok" and j["model_loaded"] is True


def test_predict_default_7_days(client):
    r = client.post("/predict", json={})
    assert r.status_code == 200
    preds = r.get_json()["predictions"]
    assert len(preds) == 7
    assert all(p["predicted_close"] > 0 for p in preds)


def test_predict_empty_body(client):
    assert client.post("/predict").status_code == 200


def test_predict_custom_days(client):
    r = client.post("/predict", json={"forecast_days": 3})
    assert len(r.get_json()["predictions"]) == 3


@pytest.mark.parametrize("bad", [0, -1, 99, "7", 2.5, True, None])
def test_predict_bad_days(client, bad):
    assert client.post("/predict", json={"forecast_days": bad}).status_code == 400


def test_predict_bad_body(client):
    r = client.post("/predict", data="not json", content_type="application/json")
    assert r.status_code == 400
    assert client.post("/predict", json=[1, 2]).status_code == 400


def test_predict_history(client):
    hist = [30000 + i * 10 for i in range(40)]
    r = client.post("/predict", json={"history": hist})
    assert r.status_code == 200
    assert client.post("/predict", json={"history": [1, 2]}).status_code == 400


def test_metrics(client):
    j = client.get("/metrics").get_json()
    assert {"mae", "rmse", "mape"} <= set(j)


def test_reload(client):
    assert client.post("/reload").status_code == 200
