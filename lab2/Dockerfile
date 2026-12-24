# По умолчанию остаётся образ лабораторной № 2. CI задаёт свою базу.
ARG PYTHON_BASE=python:3.13.18-slim-bookworm
FROM ${PYTHON_BASE} AS builder
WORKDIR /build
RUN python -m venv /opt/venv
COPY lab0/backend/requirements.txt .
RUN /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

FROM ${PYTHON_BASE} AS runtime
WORKDIR /app
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# StaticFiles в lab0 требует каталог при импорте. Сами файлы отдаёт nginx.
RUN if [ -f /etc/alpine-release ]; then \
        apk upgrade --no-cache && adduser -S -D -H -s /sbin/nologin gamelog; \
    else \
        useradd --system --no-create-home --shell /usr/sbin/nologin gamelog; \
    fi && mkdir frontend
COPY --from=builder /opt/venv /opt/venv
COPY lab0/backend/*.py ./backend/

USER gamelog
EXPOSE 8000
HEALTHCHECK --interval=5s --timeout=4s --start-period=10s --retries=5 \
    CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/api/health', timeout=3).close()"]
CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
