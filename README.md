# eks-gitops-platform

A Kubernetes platform where every release ships from Git, built in stages: locally on kind first, then on Amazon EKS.

Target design: GitHub Actions builds an image and updates a config repository, Argo CD deploys it, and Argo Rollouts releases it as a canary that Prometheus promotes or rolls back against an SLO (99% of requests succeed in under 300 ms).

This repository holds the source: the application, the cluster setup, the CI pipeline and, later, the infrastructure code and drill results. The deployment configuration lives in [eks-gitops-platform-config](https://github.com/sinex-cloud/eks-gitops-platform-config).

## Layout

| Path | Contents |
|---|---|
| `app/` | shop-api, a small FastAPI demo service with Prometheus metrics and fault injection for release drills |
| `kind/cluster.yaml` | Local cluster: 1 control-plane node and 2 workers |
| `docs/decisions/` | Decision records: what was chosen, why, and what it costs |
| `docs/results.md` | Measured results of the local drills, with screenshots |
| `.github/` | CI pipeline (tests, builds and pushes the image, updates the config repository) and Dependabot settings |
| `load-tests/` | k6 scripts for the release and failure drills |
