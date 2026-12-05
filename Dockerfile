FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY requirements.txt ./
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir -r requirements.txt

COPY judolint ./judolint
COPY scripts ./scripts
COPY pyproject.toml ./

RUN mkdir -p /data /output /evidence

EXPOSE 8000

CMD ["uvicorn", "judolint.main:app", "--host", "0.0.0.0", "--port", "8000"]
