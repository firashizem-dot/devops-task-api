# DevOps Project: Final Report
**Student:** Firas Hizem, ENICAR, 3rd year Computer Engineering
**Project:** Task API, a REST service delivered with a complete DevOps toolchain

## 1. Architecture
The service is a small Task Manager REST API written in Python/Flask (146 lines). It supports CRUD on `/tasks`, a `/health` endpoint and a `/metrics` endpoint, and runs behind Gunicorn. Data is kept in memory, so the API runs as one process with several threads. Around the service: Prometheus scrapes metrics, Grafana shows a dashboard, Jaeger collects traces sent through OpenTelemetry (OTLP/HTTP), and logs go to stdout as JSON. The same stack runs with Docker Compose for development and on Kubernetes (kind) for deployment.

## 2. Tools and workflow
- **Planning:** the work was split into 9 GitHub Issues (backend, observability, containerization, CI, SAST, CD, Kubernetes, DAST, docs), tracked on a GitHub Project board.
- **Version control:** each issue got its own feature branch and Pull Request ("Closes #n"). `main` is protected (a PR, one review and green CI are required). I exchanged peer reviews with a classmate.
- **CI/CD (GitHub Actions):** test (flake8 and pytest with coverage) → SAST → build (Docker build, Trivy image scan, push to Docker Hub tagged `latest` and with the commit SHA) → deploy to an ephemeral kind cluster, then a smoke test and a DAST scan.

## 3. Containerization
A multi-stage Dockerfile installs dependencies into a virtualenv in the builder stage. The final image is `python:3.12-slim`, runs as a non-root user (UID 10001) and has a HEALTHCHECK. `.dockerignore` keeps the build context small. `docker-compose.yml` starts the API, Prometheus, Grafana (dashboard provisioned automatically) and Jaeger together. The image is published on Docker Hub.

## 4. Observability
- **Metrics:** `http_requests_total` (labelled by method, endpoint and status), the `http_request_duration_seconds` histogram (used for p95 latency) and `tasks_created_total`. The Grafana dashboard shows requests per second, p95 latency, the 5xx error rate and the number of tasks created.
- **Logs:** one structured JSON line per request with timestamp, level, request id, method, path, status, duration and **trace_id**. Errors are logged with their stack trace.
- **Tracing:** OpenTelemetry auto-instruments Flask, and a custom `store_task` span is added. Because the `trace_id` appears in every log line, a log entry can be matched to its trace in Jaeger.

## 5. Security
- **SAST:** Bandit (Python; results uploaded as SARIF to the GitHub Security tab), Semgrep (python, flask and dockerfile rulesets) and Trivy (misconfigurations in the Dockerfile and Kubernetes manifests, plus known CVEs in the image).
- **DAST:** OWASP ZAP `zap-api-scan` runs the OpenAPI spec (`docs/openapi.yaml`) against the service deployed in kind. The HTML/JSON report is saved as a pipeline artifact.
- **Fixes driven by the scans:** security headers (`X-Content-Type-Options`, `X-Frame-Options`, CSP, `Cache-Control: no-store`), input validation (title of 1 to 200 characters), generic error messages, and a hardened pod (`runAsNonRoot`, read-only root filesystem, all capabilities dropped, seccomp `RuntimeDefault`, resource limits).

## 6. Kubernetes setup
The manifests in `k8s/` are applied with Kustomize (`kubectl apply -k k8s/`). They create a namespace, a ConfigMap (log level, OTLP endpoint), a Deployment with readiness and liveness probes on `/health` plus requests/limits, a NodePort Service (30080, mapped to `localhost:8080` by `kind-config.yaml`), and Jaeger and Prometheus inside the cluster. The CI pipeline creates a new kind cluster on every run and checks the rollout before testing it. A possible next step is a managed cloud cluster (GKE/EKS) using the same manifests.

## 7. Lessons learned
- Automate from the first commit: with CI running on every PR, problems were caught while the changes were still small.
- In-memory state and horizontal scaling don't mix. Running more than one replica or worker would need a database (PostgreSQL or Redis).
- Putting the trace id in the logs is a cheap change that makes debugging much faster.
- Security works best inside the pipeline. The DAST warnings led to concrete header fixes that took a few minutes.
- Kubernetes probes and resource limits need tuning: an initial delay that is too short makes healthy pods restart.

## 8. Evidence
All files are in `docs/evidence/`.

**Backend size: 146 lines**
![Backend size](docs/evidence/backend-lines.png)

**Unit tests: 5 passed**
![Unit tests](docs/evidence/unit-tests.png)

**SAST: Bandit, 0 issues (flake8 clean)**
![Bandit](docs/evidence/sast-bandit.png)

**Metrics endpoint (`/metrics`)**
![Metrics](docs/evidence/metrics-endpoint.png)

**Structured JSON logs**
![Logs](docs/evidence/logs-structured-json.png)

**Tracing: parent span `POST /tasks` and child span `store_task`, linked to the log line by `trace_id`**
![Tracing](docs/evidence/tracing-spans.png)

**Still to add once the pipeline has run on `main`** (the `evidence` job captures most of these automatically):
- [ ] Green GitHub Actions run (all jobs)
- [ ] Docker Hub page of the published image
- [ ] `kubectl -n task-api get pods,svc` on kind (`k8s-kubectl-get.png`)
- [ ] Grafana "Task API - Overview" dashboard (`grafana-dashboard.png`)
- [ ] Jaeger trace view (`jaeger-traces.png`, `jaeger-trace-detail.png`)
- [ ] Semgrep + Trivy results, OWASP ZAP DAST report (`dast-zap-report.png`)
