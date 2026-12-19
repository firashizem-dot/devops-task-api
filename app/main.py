"""Task Manager REST API - a small backend built to practise DevOps end to end."""
import json
import logging
import os
import sys
import time
import uuid
from threading import Lock

from flask import Flask, g, jsonify, request
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.flask import FlaskInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

SERVICE_NAME = os.getenv("SERVICE_NAME", "task-api")
VERSION = os.getenv("APP_VERSION", "1.0.0")


# ---------- Structured JSON logs ----------
class JsonFormatter(logging.Formatter):
    def format(self, record):
        span = trace.get_current_span().get_span_context()
        entry = {"ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"), "level": record.levelname,
                 "service": SERVICE_NAME, "msg": record.getMessage(),
                 "trace_id": format(span.trace_id, "032x") if span.is_valid else None}
        entry.update(getattr(record, "extra_fields", {}))
        return json.dumps(entry)


handler = logging.StreamHandler(sys.stdout)
handler.setFormatter(JsonFormatter())
log = logging.getLogger(SERVICE_NAME)
log.addHandler(handler)
log.setLevel(os.getenv("LOG_LEVEL", "INFO"))

# ---------- Tracing (OpenTelemetry -> Jaeger via OTLP) ----------
provider = TracerProvider(resource=Resource.create({"service.name": SERVICE_NAME}))
otlp = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT")
if otlp:
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=f"{otlp}/v1/traces")))
trace.set_tracer_provider(provider)
tracer = trace.get_tracer(__name__)

# ---------- Metrics (Prometheus) ----------
REQUESTS = Counter("http_requests_total", "Total HTTP requests", ["method", "endpoint", "status"])
LATENCY = Histogram("http_request_duration_seconds", "Request latency", ["method", "endpoint"])
TASKS = Counter("tasks_created_total", "Tasks created")

app = Flask(__name__)
FlaskInstrumentor().instrument_app(app, excluded_urls="/metrics,/health")  # skip scrape/probe noise

tasks, lock = {}, Lock()


@app.before_request
def start_timer():
    g.start = time.perf_counter()
    g.request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))


@app.after_request
def record(response):
    endpoint = request.url_rule.rule if request.url_rule else "unknown"
    duration = time.perf_counter() - g.start
    if endpoint != "/metrics":
        REQUESTS.labels(request.method, endpoint, response.status_code).inc()
        LATENCY.labels(request.method, endpoint).observe(duration)
        log.info("request", extra={"extra_fields": {
            "request_id": g.request_id, "method": request.method, "path": request.path,
            "status": response.status_code, "duration_ms": round(duration * 1000, 2)}})
    response.headers["X-Request-ID"] = g.request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"  # ZAP 90004
    response.headers["Content-Security-Policy"] = "default-src 'none'"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.errorhandler(Exception)
def handle_error(err):
    code = getattr(err, "code", 500)
    if code >= 500:
        log.error("unhandled error", exc_info=err, extra={"extra_fields": {"path": request.path}})
    return jsonify(error=getattr(err, "description", "internal server error")), code


@app.get("/health")
def health():
    return jsonify(status="ok", service=SERVICE_NAME, version=VERSION)


@app.get("/metrics")
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}


@app.get("/tasks")
def list_tasks():
    with lock:
        return jsonify(list(tasks.values()))


@app.post("/tasks")
def create_task():
    data = request.get_json(silent=True) or {}
    title = str(data.get("title", "")).strip()
    if not title or len(title) > 200:
        return jsonify(error="'title' is required (1-200 chars)"), 400
    with tracer.start_as_current_span("store_task"):
        task = {"id": str(uuid.uuid4()), "title": title, "done": bool(data.get("done", False))}
        with lock:
            tasks[task["id"]] = task
    TASKS.inc()
    return jsonify(task), 201


@app.get("/tasks/<task_id>")
def get_task(task_id):
    task = tasks.get(task_id)
    return (jsonify(task), 200) if task else (jsonify(error="task not found"), 404)


@app.put("/tasks/<task_id>")
def update_task(task_id):
    data = request.get_json(silent=True) or {}
    with lock:
        task = tasks.get(task_id)
        if not task:
            return jsonify(error="task not found"), 404
        if "title" in data:
            task["title"] = str(data["title"]).strip()[:200] or task["title"]
        if "done" in data:
            task["done"] = bool(data["done"])
    return jsonify(task)


@app.delete("/tasks/<task_id>")
def delete_task(task_id):
    with lock:
        if tasks.pop(task_id, None) is None:
            return jsonify(error="task not found"), 404
    return "", 204
