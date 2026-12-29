FROM python:3.13-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/src \
    MARKETECHO_DATA_DIR=/data

COPY requirements.lock .
RUN pip install --no-cache-dir --require-hashes -r requirements.lock

COPY pyproject.toml ./
COPY src ./src
COPY tests ./tests

RUN useradd --create-home app && mkdir /data && chown app /data
USER app

ENTRYPOINT ["python", "-m"]
CMD ["marketecho", "all"]
