FROM python:3.13-slim
WORKDIR /app
COPY mlflow/requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY mlflow/log_models.py mlflow/log_models.py
COPY src src
COPY models models
COPY reports reports
EXPOSE 5000
CMD ["mlflow", "server", "--host", "0.0.0.0", "--port", "5000", \
     "--backend-store-uri", "sqlite:////data/mlflow.db", \
     "--artifacts-destination", "/data/artifacts", \
     "--allowed-hosts", "localhost:*,127.0.0.1:*,mlflow:*"]
