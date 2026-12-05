<p align="center"><img src="docs/assets/hero.svg" alt="eks-gitops-platform: releases that roll themselves back. A bad release on Amazon EKS was aborted after 90 seconds." width="100%"></p>

<p align="center"><a href="https://github.com/sinex-cloud/eks-gitops-platform/actions/workflows/release.yaml"><img src="https://github.com/sinex-cloud/eks-gitops-platform/actions/workflows/release.yaml/badge.svg" alt="CI status"></a></p>

**Every release ships from Git as a canary. Prometheus promotes it or rolls it back automatically against an SLO: 99% of requests succeed in under 300 ms.**

It was built and tested on a local kind cluster, then run on Amazon EKS, where load tests and failure drills measured how it behaves. This repository holds the application, the cluster setup, the CI pipeline, the Terraform code and the measured results. The deployment configuration lives in [eks-gitops-platform-config](https://github.com/sinex-cloud/eks-gitops-platform-config).

## How it works

<p align="center"><img src="docs/assets/flow.svg" alt="Ship lane: push to main, GitHub Actions, GHCR image, config repository commit, Argo CD sync, cluster. Release lane: canary 20 percent, canary 50 percent, Prometheus gate, then promote or abort." width="100%"></p>

- **Two repositories.** CI writes only the image tag into the config repository, and Argo CD reads only that repository. Code history and deployment history stay separate.
- **Argo CD app-of-apps.** One root application creates everything else: Argo Rollouts, kube-prometheus-stack, metrics-server, the AWS Load Balancer Controller (EKS only) and shop-api.
- **Release gate.** While a canary runs, Prometheus is queried every 30 s for the canary pods only. Two failed checks abort the release.
- **Environments.** `local` runs on kind and splits traffic by pod count. `eks` runs on Amazon EKS and splits traffic with exact weights through an Application Load Balancer.

## Results

<p align="center"><img src="docs/assets/results.svg" alt="Measured on Amazon EKS: bad release aborted in 90 s, 0 of 109,501 requests failed in a 6x spike, pod back 33 s after node loss, rebuild from Git in about 22 minutes" width="100%"></p>

All numbers were measured. Load came from k6 at 50 requests per second (300 for the spike). On EKS the load generator ran on a laptop in Tunisia, so about 85 ms of every EKS latency is network. Full details, caveats and screenshots are in [docs/results.md](docs/results.md).

| Drill | kind (local) | EKS (eu-north-1) |
|---|---|---|
| Bad release (`FAULT_ERROR_RATE=0.5`) | Aborted 90 s after the canary started | Aborted after 90 s, all traffic back on stable after about 96 s |
| Good release | Canary start to 100% in 2 min 26 s | Canary start to 100% in 2 min 2 s, 0.23% of requests failed in the promotion minute |
| Node loss | All 5 pods Ready 5 min 56 s after `docker stop` | Replacement pod Ready 33 s after the instance was terminated, replacement node Ready after 97 s |
| Traffic spike (50 to 300 requests/s) | 5 to 10 pods, all Ready 60 s after the spike began | 2 to 6 pods, first scale-up after 38 s, all Ready after 1 min 44 s, 0 failed of 109,501 requests |
| Rebuild from Git | App serving after 5 min 34 s | App serving after about 22 min (46 Terraform resources in 11 min 15 s, one manual certificate fix) |

The node loss numbers are not comparable. `docker stop` looks like a silent crash, so Kubernetes waits its default 300 s before moving pods. Terminating an EC2 instance is a graceful shutdown, so pods move at once.

<p align="center"><img src="docs/images/eks-bad-release-auto-rollback-dashboard.png" alt="Grafana on EKS: canary with 50% errors, aborted after 90 s" width="100%"></p>

## What went wrong, and what it taught

- **The ALB webhook certificate changed on every sync.** The Load Balancer Controller chart generates a new certificate on each render, so Argo Rollouts' Ingress changes were rejected for about 76 s and the first bad release took 2 min 46 s to leave the canary. Fixed with `ignoreDifferences` in Argo CD (decision 0006), and the second run took 96 s.
- **The same component broke a fresh install.** After rebuilding the cluster, the webhooks trusted a different CA than the certificate the controller served, and `shop-api` could not create its Ingress. I proved the mismatch with `openssl verify` and patched the webhooks by hand, which cost about 5 minutes. I did not find why the CAs differed at first creation.
- **A good release was not zero downtime.** 83 of 35,992 requests failed (0.23%), all as 503s from the ALB in the minute the rollout completed. The cause is not proven.
- **Both pods landed on one node** after the spike scale-down. Topology spread constraints fixed that, but they only apply when a pod is scheduled, so after a node loss both pods ended up on the surviving node again.
- **The release gate fails open without traffic.** With no requests, the queries return 0 and the canary counts as healthy (decision 0004).

## Design decisions

| Record | Decision |
|---|---|
| [0001](docs/decisions/0001-separate-code-and-config-repositories.md) | Separate code and config repositories |
| [0002](docs/decisions/0002-ci-updates-config-repository-with-a-deploy-key.md) | CI updates the config repository with a deploy key |
| [0003](docs/decisions/0003-app-of-apps-instead-of-applicationset.md) | App-of-apps instead of ApplicationSet |
| [0004](docs/decisions/0004-slo-gated-canary-releases.md) | SLO-gated canary releases |
| [0005](docs/decisions/0005-aws-account-constraints.md) | AWS account constraints: no OIDC, GHCR instead of ECR |
| [0006](docs/decisions/0006-eks-design-choices.md) | EKS design choices |

## Constraints

The AWS account is the "new experience" Free plan (Builder ID sign-in, no root user), and I chose not to add a payment card. That has consequences:

- **Region.** The account is locked to `eu-north-1` (Stockholm).
- **No GitHub OIDC.** The account's managed policy blocks IAM identity providers (the console shows "Feature unavailable"), so GitHub Actions cannot assume an AWS role. CI has no AWS access at all.
- **No ECR from CI.** Images are published to GHCR (public) and the cluster pulls them without credentials.
- **Terraform runs from my laptop** with short-lived credentials from `aws login`. No access keys exist anywhere.
- **IRSA is not available** for the same reason, so the Load Balancer Controller uses EKS Pod Identity.

On a paid account, CI would sign in with an OIDC role and push to ECR. Only the registry and the CI login step would change. Source: [AWS account reference, services supported by the new account experience](https://docs.aws.amazon.com/accounts/latest/reference/supported-services-sign-up-new.html).

## Layout

| Path | Contents |
|---|---|
| `app/` | shop-api, a small FastAPI demo service with Prometheus metrics and fault injection for release drills |
| `kind/cluster.yaml` | Local cluster: 1 control-plane node and 2 workers |
| `infra/` | Terraform for AWS: VPC, EKS cluster and the Load Balancer Controller role |
| `load-tests/` | k6 scripts for the release and failure drills |
| `docs/decisions/` | Decision records: what was chosen, why, and what it costs |
| `docs/results.md` | Measured results on kind and EKS, with screenshots |
| `.github/` | CI pipeline (tests, builds and pushes the image, updates the config repository) and Dependabot settings |

## How to run

<details>
<summary><b>Locally on kind, or on Amazon EKS</b></summary>

#### Locally on kind (free)

Requires Docker, kind, kubectl, helm and k6.

```bash
kind create cluster --config kind/cluster.yaml --name gitops-local
```

Then follow the bootstrap steps in the [config repository](https://github.com/sinex-cloud/eks-gitops-platform-config#bootstrap-a-cluster). Argo CD deploys everything, and the app answers on `http://localhost:8080`. Run a load test with `k6 run load-tests/steady-traffic.js`.

To try a bad release, set `faults.errorRate: 0.5` in `envs/local/shop-api/values.yaml` of the config repository while k6 runs.

#### On EKS (costs about $0.34 per hour)

Requires an AWS account, the AWS CLI signed in with `aws login`, and Terraform.

1. `cd infra && terraform init && terraform apply` creates the VPC, the cluster and the controller role (about 11 min).
2. Put the new `terraform output -raw vpc_id` into `envs/eks/aws-load-balancer-controller/values.yaml` of the config repository, then commit and push.
3. Update kubeconfig with `aws eks update-kubeconfig --name gitops-eks`, then bootstrap Argo CD with `bootstrap/eks/root.yaml` as in the config repository README.
4. If `shop-api` stays degraded with `x509` errors from the load balancer webhooks, see "What went wrong" above.
5. Before `terraform destroy`, delete the shop-api application so the controller removes the ALB. Otherwise the ALB blocks the VPC deletion.

On EKS the image tag in `envs/eks` is changed by a commit to the config repository. CI updates `envs/local` only.

</details>

## Limitations and next steps

- Add a third gate check that requires a minimum request count, so the gate cannot pass without traffic.
- Remove the promotion-minute 503s with Argo Rollouts target group verification, pod readiness gates and a `preStop` delay.
- Provide the webhook certificates from cert-manager so a fresh install cannot get mismatched CAs.
- Give Prometheus a persistent volume so a node loss does not erase its history.
- Add a descheduler so pods spread again after a node loss.
- Show the burn-rate alert firing with a longer bad release. It has not fired in any drill.
- On a paid account, switch CI to an OIDC role and ECR.
