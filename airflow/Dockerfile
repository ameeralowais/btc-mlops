FROM apache/airflow:2.9.3-python3.10
COPY requirements.txt /tmp/requirements.txt
# Airflow pins flask/pandas etc. via its constraints; install only what we add.
RUN pip install --no-cache-dir pandas scikit-learn joblib yfinance requests
