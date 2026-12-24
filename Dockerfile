FROM python:3.13-slim

ENV PYTHONUTF8=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1 NUMBA_CACHE_DIR=/app/ma-may
WORKDIR /app

COPY requirements.txt constraints.txt ./
RUN pip install --no-cache-dir -r requirements.txt -c constraints.txt

COPY visearch visearch
RUN useradd --system visearch && mkdir /data ma-may && chown visearch /data ma-may
USER visearch
# Biên dịch lõi ngay khi dựng ảnh để lần chạy đầu không phải chờ.
RUN python -c "from visearch.core.engine import compile_kernels; compile_kernels()"

VOLUME /data
EXPOSE 8000
CMD ["python", "-m", "visearch", "--data", "/data", "--host", "0.0.0.0", "--no-browser"]
