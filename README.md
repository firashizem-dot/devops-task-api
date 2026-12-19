# Task API: DevOps end-to-end project

A small **Task Manager REST API** (Flask, under 150 lines) shipped with a full DevOps toolchain:
CI/CD, Docker, Kubernetes, observability (metrics, logs, tracing) and security scans (SAST + DAST).

![CI/CD](https://github.com/firashizem-dot/devops-task-api/actions/workflows/ci-cd.yml/badge.svg)

## Architecture

```
            ┌──────────── GitHub ─────────────┐
 Issues ──► │ PR ─► Actions: lint+test ─► SAST │──► Docker Hub (image :latest, :sha)
            │        └► build ─► Trivy ─► kind deploy ─► smoke test ─► ZAP DAST │
            └─────────────────────────────────┘
 Runtime (docker-compose or Kubernetes):
   client ──► task-api :8080 ──/metrics──► Prometheus ──► Grafana dashboard
                  │  JSON logs ─► stdout (kubectl logs / docker logs)
                  └─ OTLP traces ─► Jaeger UI
```

| Area | Tool |
|---|---|
| Backend | Python 3.12, Flask, Gunicorn |
| Tests / lint | pytest + coverage, flake8 |
| CI/CD | GitHub Actions |
| Container | Docker (multi-stage, non-root), Docker Compose, Docker Hub |
| Orchestration | Kubernetes on kind (or minikube) |
| Metrics | prometheus_client → Prometheus → Grafana |
| Logs | Structured JSON logs (request id, trace id, status, duration) |
| Tracing | OpenTelemetry → Jaeger (OTLP/HTTP) |
| SAST | Bandit, Semgrep, Trivy (config + image) |
| DAST | OWASP ZAP API scan |

## Project structure

```
app/main.py                 # the API (147 lines)
tests/test_api.py           # unit tests
Dockerfile, docker-compose.yml
k8s/                        # namespace, configmap, deployment, service, Jaeger + Prometheus
monitoring/                 # Prometheus config + Grafana datasource & dashboard
.github/workflows/ci-cd.yml # pipeline
docs/openapi.yaml           # API spec (also used by ZAP)
scripts/setup_github.sh     # creates the GitHub Issues
REPORT.md                   # final report
```

## API

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Health check |
| GET | `/metrics` | Prometheus metrics |
| GET | `/tasks` | List tasks |
| POST | `/tasks` | Create a task `{"title": "...", "done": false}` |
| GET | `/tasks/{id}` | Get one task |
| PUT | `/tasks/{id}` | Update title / done |
| DELETE | `/tasks/{id}` | Delete a task |

```bash
curl -X POST localhost:8080/tasks -H "Content-Type: application/json" -d '{"title":"Write Dockerfile"}'
# {"done":false,"id":"ec98...","title":"Write Dockerfile"}
curl localhost:8080/tasks
curl -X PUT localhost:8080/tasks/<id> -H "Content-Type: application/json" -d '{"done":true}'
curl -X DELETE localhost:8080/tasks/<id>
curl localhost:8080/metrics | grep http_requests_total
```

## 1. Run locally (Python)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
pytest --cov=app                 # tests
flake8 --max-line-length 110 app tests
bandit -r app                    # SAST locally
gunicorn -b 0.0.0.0:8080 app.main:app
```

## 2. Run with Docker

```bash
docker build -t task-api .
docker run -p 8080:8080 task-api

# full stack: API + Prometheus + Grafana + Jaeger
docker compose up --build
```

| Service | URL |
|---|---|
| API | http://localhost:8080 |
| Prometheus | http://localhost:9090 |
| Grafana (admin/admin) | http://localhost:3000 → dashboard "Task API - Overview" |
| Jaeger | http://localhost:16686 → service `task-api` |

Publish the image yourself:
```bash
docker tag task-api <dockerhub-user>/task-api:latest
docker push <dockerhub-user>/task-api:latest
```

## 3. Deploy on Kubernetes (kind)

```bash
kind create cluster --name devops --config kind-config.yaml
docker build -t task-api:local .
kind load docker-image task-api:local --name devops
sed -i 's#DOCKERHUB_USERNAME/task-api:latest#task-api:local#' k8s/deployment.yaml   # or use your Docker Hub image
kubectl apply -k k8s/
kubectl -n task-api rollout status deployment/task-api
curl localhost:8080/health                         # NodePort 30080 mapped to host 8080

kubectl -n task-api logs deploy/task-api -f        # structured logs
kubectl -n task-api port-forward svc/jaeger 16686  # traces
kubectl -n task-api port-forward svc/prometheus 9090
```
With **minikube**: `minikube start`, `minikube image load task-api:local`, `kubectl apply -k k8s/`, then `minikube service task-api -n task-api`.

## 4. CI/CD pipeline

`.github/workflows/ci-cd.yml` runs on every PR and push to `main`:

1. **test**: flake8 + pytest with coverage
2. **sast**: Bandit (results sent to the GitHub Security tab), Semgrep (python/flask/dockerfile rules), Trivy misconfiguration scan
3. **build**: Docker build, Trivy image scan, push to Docker Hub (`latest` + commit SHA) on `main`
4. **deploy-and-dast**: creates a kind cluster, deploys the manifests, runs a smoke test, then runs an **OWASP ZAP** API scan; the report is uploaded as an artifact

**Required repository secrets:** `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN` (a Docker Hub access token).

## 5. GitHub workflow (issues, PRs, reviews)

```bash
gh auth login
./scripts/setup_github.sh            # creates one issue per task
git checkout -b feat/observability   # one branch + PR per issue ("Closes #2")
```
Protect `main` (Settings → Branches): require PRs, 1 approval and a passing CI check.
Ask a classmate to review at least one PR, and review one of theirs with constructive comments.

## Observability evidence

- **Metrics**: `http_requests_total{method,endpoint,status}`, `http_request_duration_seconds` (histogram), `tasks_created_total`
- **Logs** (one JSON line per request):
  ```json
  {"ts":"2026-12-19T14:47:41","level":"INFO","service":"task-api","msg":"request","trace_id":"b6432d77f0fed9db88abdb7539acb11f","request_id":"5bdbd1b5-...","method":"POST","path":"/tasks","status":201,"duration_ms":0.31}
  ```
- **Tracing**: every request gets a span (Flask auto-instrumentation) plus a custom `store_task` child span; the `trace_id` in the logs links logs to traces in Jaeger.

## Security

- SAST: Bandit, Semgrep, Trivy config & image scans
- DAST: OWASP ZAP API scan of the running service
- Hardening: non-root user, read-only root FS, dropped capabilities, seccomp, resource limits, input validation, security headers (`nosniff`, `X-Frame-Options`, CSP, `no-store`)
