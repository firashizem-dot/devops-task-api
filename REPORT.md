# DevOps Project: Final Report
**Student:** Firas Hizem, ENICAR, 3rd year Computer Engineering
**Repository:** https://github.com/firashizem-dot/devops-task-api · **Image:** https://hub.docker.com/r/firasadmin11/task-api

## 1. Architecture
The service is a small Task Manager REST API written in Python/Flask (147 lines). It supports CRUD on `/tasks`, plus `/health` and `/metrics`, and runs behind Gunicorn. Data is kept in memory, so the API runs as one process with 4 threads. Around it: Prometheus scrapes the metrics, Grafana shows a provisioned dashboard, Jaeger receives OpenTelemetry traces over OTLP/HTTP, and every request is logged to stdout as one JSON line. The same stack runs with Docker Compose for development and on Kubernetes (kind) in the pipeline.

## 2. Tools and workflow
- **Planning:** 9 GitHub Issues, one per task (backend, containerization, observability, Kubernetes, CI/CD, SAST, deploy + DAST, evidence, docs), each with acceptance criteria.
- **Version control:** each issue has its own branch and Pull Request (`Closes #n`). From the pipeline PR onward, a PR was merged only once all its checks were green. Reviewing the first evidence run led to 5 follow-up PRs (#19–#23).
- **CI/CD (GitHub Actions)**, 6 jobs: `test` (flake8 and pytest with coverage) and `sast` → `build` (Docker build, Trivy image scan, push to Docker Hub tagged `latest` and with the commit SHA) → `deploy-and-dast` (kind cluster, smoke test, OWASP ZAP) and `observability` (Compose stack and screenshots) → `evidence` (collects all results into the `evidence` branch). A full run takes about 7 minutes.

## 3. Containerization
The Dockerfile has two stages. The builder installs dependencies into a virtualenv. The final image is `python:3.12-slim` (about 50 MB compressed), runs as non-root UID 10001 and has a HEALTHCHECK. `.dockerignore` keeps the build context small. `docker-compose.yml` starts the API, Prometheus, Grafana and Jaeger together. Every push to `main` publishes `firasadmin11/task-api:latest` and `:<commit-sha>`.

## 4. Observability
- **Metrics:** `http_requests_total{method,endpoint,status}`, the `http_request_duration_seconds` histogram and `tasks_created_total`. The Grafana dashboard shows requests per second, p95 latency, the 5xx error rate and the number of tasks created.
- **Logs:** one structured JSON line per request with level, request id, **trace_id**, method, path, status and duration. Errors are logged with their stack trace.
- **Tracing:** Flask is auto-instrumented with OpenTelemetry, and a custom `store_task` child span is added. `/metrics` and `/health` are excluded from tracing: Prometheus scrapes and Kubernetes probes were filling Jaeger with noise. Because the `trace_id` appears in every log line, a log entry can be matched to its trace in Jaeger.

## 5. Security
| Check | Tool | Result |
|---|---|---|
| SAST (Python) | Bandit, fails the build on medium/high | 0 issues |
| SAST (code + Dockerfile) | Semgrep, 158 rules | 0 findings |
| Image vulnerabilities | Trivy image scan | 0 vulnerabilities (OS and Python packages) |
| Misconfigurations | Trivy config scan | task-api: 3 MEDIUM (explained below). Third-party Jaeger/Prometheus manifests: 14 |
| DAST | OWASP ZAP API scan of the deployed API | 118 PASS, **0 FAIL**, 2 WARN |

The first ZAP run reported 3 warnings. *Cross-Origin-Resource-Policy missing* (90004) was fixed in PR #23. The two that remain are expected here: *HTTP Only Site* (TLS terminates in front of the service in production) and *XSS weakness in JSON response* (responses are `application/json` with `nosniff` and a `default-src 'none'` CSP). The 3 Trivy findings on task-api are: no pinned tag (the deployment uses `:latest`; CI replaces it with the build tag), images from Docker Hub, and a ConfigMap key named like a secret (`LOG_LEVEL`). Hardening in place: non-root user, read-only root filesystem, all capabilities dropped, seccomp `RuntimeDefault`, resource limits, input validation and security headers.

## 6. Kubernetes setup
The manifests in `k8s/` are applied with Kustomize (`kubectl apply -k k8s/`). They create a namespace, a ConfigMap, a Deployment (readiness and liveness probes on `/health`, requests/limits, securityContext), a NodePort Service (30080, mapped to `localhost:8080` by `kind-config.yaml`), and Jaeger and Prometheus in the same namespace. On every run the pipeline creates a new kind cluster (Kubernetes v1.35), waits for the rollouts, then calls the API through the NodePort. A next step would be a managed cloud cluster using the same manifests.

## 7. Lessons learned
- **Pin versions, but watch them.** `aquasecurity/trivy-action@0.28.0` stopped resolving because the project moved to `v`-prefixed tags, and the build failed until it was pinned to `v0.36.0`.
- **Least privilege needs the right privilege.** The first Docker Hub token most likely lacked write access, so the push failed with "insufficient scopes". A Read & Write token fixed it.
- **Observability needs curation.** Tracing every Prometheus scrape and health probe buried the real requests in Jaeger. Excluding them made the traces useful.
- **Automate the evidence.** Screenshots taken by the pipeline are reproducible. They also exposed two bugs: the Grafana screenshot was taken before the app had loaded, and the error-rate panel showed "No data" instead of 0%.
- **In-memory state and scaling don't mix.** Running more than one replica or worker would need a database (PostgreSQL or Redis).

## 8. Evidence
Captured automatically by CI run #22 (all jobs green). Files are in `docs/evidence/`, and every run refreshes them on the `evidence` branch.

**CI/CD pipeline: all 6 jobs green**
![GitHub Actions run](docs/evidence/github-actions-run.png)

**Docker Hub: image published with `latest` + commit-SHA tags**
![Docker Hub](docs/evidence/dockerhub-image.png)

**Unit tests**
![Unit tests](docs/evidence/unit-tests.png)

**Kubernetes (kind): `kubectl get nodes` / `get pods,svc,deploy`**
![kubectl](docs/evidence/k8s-kubectl-get.png)

**API calls through the NodePort, and pod logs**
![API calls on kind](docs/evidence/k8s-api-calls.png)
![Pod logs](docs/evidence/logs-k8s-task-api.png)

**Metrics: `/metrics` endpoint and Prometheus**
![Metrics endpoint](docs/evidence/metrics-endpoint.png)
![Prometheus](docs/evidence/prometheus-metrics.png)

**Dashboard: Grafana "Task API - Overview"**
![Grafana](docs/evidence/grafana-dashboard.png)

**Structured JSON logs**
![Logs](docs/evidence/logs-structured-json.png)

**Tracing: Jaeger trace list and one `POST /tasks` trace with its `store_task` child span**
![Jaeger traces](docs/evidence/jaeger-traces.png)
![Jaeger trace detail](docs/evidence/jaeger-trace-detail.png)

**SAST: Bandit, Semgrep, Trivy**
![Bandit](docs/evidence/sast-bandit.png)
![Semgrep](docs/evidence/sast-semgrep.png)
![Trivy image](docs/evidence/trivy-image-excerpt.png)
![Trivy config](docs/evidence/sast-trivy-config-excerpt.png)

**DAST: OWASP ZAP (full HTML report in `docs/evidence/dast-zap-report.html`)**
![ZAP](docs/evidence/dast-zap-excerpt.png)
