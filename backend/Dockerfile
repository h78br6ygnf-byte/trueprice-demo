FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY scripts ./scripts
RUN addgroup --system trueprice && adduser --system --ingroup trueprice trueprice \
    && mkdir -p /data \
    && chown -R trueprice:trueprice /app /data

ENV TRUEPRICE_DB=/data/trueprice.sqlite3
EXPOSE 8000
USER trueprice
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
