# One image for the API, the collector service and the migrations.
# Build context: repository root. CPU torch only (the PyPI wheels carry CUDA).
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /srv/lguitou
COPY constraints.txt ./
COPY api ./api
COPY ingest ./ingest
RUN pip install --extra-index-url https://download.pytorch.org/whl/cpu \
      -c constraints.txt "./api[ml]" "./ingest[llm]" \
 && useradd --system --uid 10001 --home-dir /srv/lguitou lguitou \
 && mkdir -p /srv/lguitou/data \
 && chown -R lguitou /srv/lguitou/data
USER lguitou
EXPOSE 8000
CMD ["uvicorn", "lguitou_api.main:app", "--host", "0.0.0.0", "--port", "8000", \
     "--proxy-headers", "--forwarded-allow-ips=*"]
