# Kubernetes

Kubernetes manifests live here, organized with Kustomize.

- `base/`     — base manifests shared across environments
- `overlays/` — environment-specific patches (dev, staging, prod)

Not yet populated. The system runs on Docker Compose today.
When migrating, each `worker` becomes a `Deployment` and each `job` becomes a `CronJob`.
