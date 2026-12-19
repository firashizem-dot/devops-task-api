# ---- build stage: install deps into a virtualenv ----
FROM python:3.12-slim AS builder
WORKDIR /build
COPY requirements.txt .
RUN python -m venv /venv && /venv/bin/pip install --no-cache-dir -r requirements.txt

# ---- runtime stage: small, non-root image ----
FROM python:3.12-slim
LABEL org.opencontainers.image.title="task-api" \
      org.opencontainers.image.description="Task Manager REST API - DevOps project"
ENV PATH="/venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8080
RUN useradd --uid 10001 --no-create-home appuser
WORKDIR /srv
COPY --from=builder /venv /venv
COPY app ./app
USER 10001
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:8080/health')" || exit 1
# 1 worker + threads: tasks are kept in memory, so one process keeps state consistent
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "1", "--threads", "4", "app.main:app"]
