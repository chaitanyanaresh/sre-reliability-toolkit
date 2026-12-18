# Cloud-native release reliability lab

This independent portfolio lab extends the SRE Reliability Toolkit from
historical synthetic telemetry to **live local HTTP release checks**. It does
not require a cloud account, employer data, or paid infrastructure.

## Architecture

```mermaid
flowchart LR
  Gate[Python release gate] --> B[Baseline checkout API]
  Gate --> C[Candidate checkout API]
  B --> M[Prometheus counters]
  C --> M
  Gate --> D{Sample SLO checks}
  D -->|Pass| P[PROMOTE recommendation]
  D -->|Fail| H[HOLD recommendation]
```

## Quick start (Python 3.12+, three terminals)

```bash
# 1: healthy baseline
python -m release_lab.service --port 8081
# 2: faulty candidate (every fifth request returns HTTP 503)
python -m release_lab.service --port 8082 --fail-every 5
# 3: sample both endpoints
python -m release_lab.gate http://127.0.0.1:8081/checkout http://127.0.0.1:8082/checkout
```

Expected: HOLD, 20 candidate failures in 100 requests, 80% availability,
1 allowed failed request and -19 remaining at the default 99% sample
availability threshold. Exit code 1. Stop the candidate and restart without
`--fail-every 5`, then run the gate again; healthy local endpoints should
produce PROMOTE (exit 0), provided latency thresholds are met.

```bash
python -m unittest discover -s tests -p test_release_lab.py -v
```

The gate checks both baseline and candidate; insufficient samples, sample error budget violations, and excessive p95 latency block release. Transport errors count as failed requests.
It only recommends promotion or hold; it never deploys or rolls back automatically.
A 100-request sample is a teaching threshold, not a statistically sufficient
production SLO window or automatic change authorization. The existing toolkit
covers longer-window SLOs and incident reports.

## Container and monitoring templates

```bash
docker compose -f release_lab/compose.yaml up --build
# Run the same gate command above to generate traffic.
# Prometheus UI: http://127.0.0.1:9090
docker compose -f release_lab/compose.yaml down
```

PromQL examples (run traffic repeatedly for rates to populate):
- `sum by (track) (lab_checkout_requests_total)`
- `sum by (track) (lab_checkout_requests_total{status="503"})`
- `sum by (track) (rate(lab_checkout_requests_total{status="503"}[1m])) / sum by (track) (rate(lab_checkout_requests_total[1m]))`

For a local kind cluster, build and load the image, then use a dedicated namespace:

```bash
docker build -f release_lab/Dockerfile -t checkout-lab:local .
kind load docker-image checkout-lab:local
kubectl create namespace release-lab
kubectl -n release-lab apply -f release_lab/kubernetes.yaml
kubectl -n release-lab rollout status deployment/checkout-lab
kubectl -n release-lab port-forward svc/checkout-lab 8081:8080
# Cleanup this lab namespace only:
kubectl delete namespace release-lab
```

The Kubernetes template uses non-root containers, resource requests/limits,
readiness/liveness probes, rolling updates and a ClusterIP service. Its probes
check process health, not application SLOs; the gate checks checkout outcomes.

## Multi-cloud design

The container and Kubernetes template are provider-neutral starting points
for AWS EKS, Azure AKS, and GCP GKE, subject to registry, IAM and network
configuration. The parent repository also contains a GCP Cloud Run and Cloud
Monitoring Terraform scaffold. No cloud resources are created by this lab.
Existing GitHub Actions CI discovers the new tests under `tests/`.

## Verification scope

Python gate unit checks and real loopback HTTP integration are tested locally.
The Docker, Compose, Prometheus and Kubernetes configurations are templates;
they require their respective runtimes for execution. No live cloud deployment,
production traffic, automatic rollback or production security certification
is claimed.
