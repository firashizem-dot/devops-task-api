#!/usr/bin/env bash
# Creates the project's GitHub Issues (one per task) with the GitHub CLI.
# Usage: gh auth login && ./scripts/setup_github.sh
set -euo pipefail
gh label create task --color 0E8A16 --description "DevOps project task" --force >/dev/null
while IFS='|' read -r title body; do
  gh issue create --title "$title" --body "$(printf '%b' "$body")" --label task
done <<'TASKS'
Backend: Task REST API (CRUD) with unit tests|Build a small Flask REST API to manage tasks.\n\n**Acceptance criteria**\n- [ ] CRUD on `/tasks` + `/health`\n- [ ] Input validation (title 1-200 chars)\n- [ ] Under 150 lines\n- [ ] pytest unit tests\n- [ ] OpenAPI spec in `docs/openapi.yaml`
Containerization: Dockerfile and docker-compose|Package the service as a container.\n\n**Acceptance criteria**\n- [ ] Multi-stage Dockerfile, non-root user, HEALTHCHECK\n- [ ] `.dockerignore`\n- [ ] `docker-compose.yml` with the API and the observability stack
Observability: metrics, structured logs, tracing, dashboard|Make the service observable.\n\n**Acceptance criteria**\n- [ ] Prometheus `/metrics` (request count, latency, tasks created)\n- [ ] Structured JSON logs with request id and trace id\n- [ ] OpenTelemetry traces exported to Jaeger\n- [ ] Grafana dashboard provisioned automatically
Kubernetes: manifests for kind / minikube|Deploy the service on a local Kubernetes cluster.\n\n**Acceptance criteria**\n- [ ] Namespace, ConfigMap, Deployment, Service (NodePort)\n- [ ] Readiness/liveness probes, resource limits, securityContext\n- [ ] Jaeger + Prometheus in the cluster\n- [ ] `kind-config.yaml` mapping the NodePort to localhost:8080
CI/CD: lint, test, build and push to Docker Hub|Automate build and test with GitHub Actions.\n\n**Acceptance criteria**\n- [ ] flake8 + pytest with coverage on every PR\n- [ ] Docker build + Trivy image scan\n- [ ] Push `latest` and commit-SHA tags to Docker Hub on main
Security: SAST scans (Bandit, Semgrep, Trivy config)|Static security testing in the pipeline.\n\n**Acceptance criteria**\n- [ ] Bandit gate (fails on medium/high)\n- [ ] Semgrep python/flask/dockerfile rules\n- [ ] Trivy misconfiguration scan of Dockerfile + manifests\n- [ ] Bandit SARIF in the Security tab
CD + DAST: deploy to kind and run OWASP ZAP|Deploy in CI and scan the running API.\n\n**Acceptance criteria**\n- [ ] Ephemeral kind cluster, manifests applied, rollout checked\n- [ ] Smoke test of the deployed API\n- [ ] OWASP ZAP API scan with the OpenAPI spec, report saved as artifact
Evidence: automated observability screenshots in CI|Collect proof for the report automatically.\n\n**Acceptance criteria**\n- [ ] Run the compose stack in CI and generate traffic\n- [ ] Screenshots of Grafana, Prometheus and Jaeger\n- [ ] kubectl output, logs and scan results rendered as images\n- [ ] Published to the `evidence` branch
Docs: README and final report|Document the project.\n\n**Acceptance criteria**\n- [ ] README: setup, local run, Docker usage, API examples\n- [ ] 1-2 page report: architecture, tools, observability, security, Kubernetes, lessons learned\n- [ ] Evidence screenshots in the report
TASKS
