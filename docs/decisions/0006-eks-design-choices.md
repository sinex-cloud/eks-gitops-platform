# 0006. EKS design choices

Status: accepted (2026-12-04)

## Context

The EKS cluster exists only for drills, so it must be cheap, quick to create and destroy, and work within the account limits in decision 0005.

## Decision

- **Network.** One VPC, 2 availability zones, public subnets only, no NAT gateway. Nodes get public IPs.
- **Cluster.** `terraform-aws-modules/eks`, Kubernetes 1.37, one managed node group of 2 `c7i-flex.large` nodes, no KMS key and no CloudWatch log group.
- **Load balancer.** The AWS Load Balancer Controller runs with EKS Pod Identity. Argo Rollouts shifts traffic with exact weights through an ALB (`stableService`, `canaryService`, an Ingress with `target-type: ip`).
- **Webhook certificates.** Argo CD ignores differences on the controller's TLS Secret and on the `caBundle` of its two webhook configurations, and respects those ignores when syncing.
- **Pod spread.** shop-api uses `topologySpreadConstraints` on hostname, enabled only in `envs/eks`.

## Why

- **No NAT gateway:** a NAT gateway costs money every hour and the drills do not need private subnets. Nodes only accept traffic from inside the cluster, and the ALB is the only public entry point.
- **Pod Identity:** IRSA needs an IAM OIDC provider, which this account cannot create.
- **ALB weights:** pod-count splitting on kind gives only approximate percentages. The ALB gives exact 20% and 50% steps.
- **Webhook ignores:** the chart generates a new certificate on every render, so each sync made the API server reject Ingress changes for 1 to 2 minutes. The first bad release took 2 min 46 s to leave the canary. After the fix it took about 96 s.
- **Spread on EKS only:** after a scale-down both pods sat on one node, so losing it would have been an outage. On kind the tainted control-plane node would count as an empty domain and block scheduling.

## Trade-offs

- **The webhook fix is not complete.** It stops certificates changing on later syncs, but a fresh install once started with webhooks that trusted a different CA than the serving certificate. I patched the webhooks by hand and did not find the cause. Certificates from cert-manager would remove the problem and are out of scope.
- **Spread is applied at scheduling time only.** After a node loss both pods ended up on the surviving node and stayed there. A descheduler would fix that.
- **The controller runs one replica** to keep the cluster small, so losing its node pauses Ingress changes until it returns.
- **Prometheus has no persistent volume.** It loses its history when its node is lost.
