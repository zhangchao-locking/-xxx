FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

ENV PAPER_LIBRARY_DIR=/data/papers
ENV PAPER_INDEX_DIR=/data/paper-index
ENV SERVICE_PORT=8010

EXPOSE 8010

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8010"]
