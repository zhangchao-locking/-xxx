FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

ENV LITERATURE_SERVICE_URL=http://literature-service:8010
ENV JOB_STORE_DIR=/data/paper-index/jobs
ENV SERVICE_PORT=8011
ENV DEFAULT_RUNNER=stub

EXPOSE 8011

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8011"]
