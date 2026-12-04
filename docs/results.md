# Results

Local results were measured on a kind cluster (`gitops-local`: 1 control plane and 2 workers) on 2026-12-03, with k6 against `localhost:8080`. EKS results were measured on 2026-12-04 and are in the sections for EKS below. The AWS cost is not measured yet.

## Summary on kind

| Drill | What was done | Result |
|---|---|---|
| Push to running pods | Code change pushed to `main`, built by CI, deployed by Argo CD | New pods running 5 min 4 s after the push (CI plus the Argo CD Git poll, default 3 min) |
| Good release | New image shipped as a canary under 50 requests/s | Canary start to 100% in 2 min 26 s, analysis successful |
| Bad release | `FAULT_ERROR_RATE=0.5` pushed to the config repository under 50 requests/s | Aborted automatically 90 s after the canary started, peak user-facing 5xx ratio 20.9% |
| Node loss | `docker stop` of a worker with 2 of 5 pods on it, under 50 requests/s | All 5 pods Ready again 5 min 56 s after the stop, 1.01% of requests failed during the 12 min run |
| Traffic spike | 50 to 300 requests/s in 30 s, held 5 min | 5 to 10 pods, all Ready 60 s after the spike began, p95 3.81 ms, 0 failed requests |
| Rebuild from Git | Cluster deleted, recreated, Argo CD bootstrapped | App serving after 5 min 34 s, all 5 applications Synced and Healthy after 6 min 10 s |
| Cost | AWS Billing console | Not measured yet (milestone 4) |

## Details on kind

### Bad release

The gate (decision 0004) checks the canary pods only, every 30 s after a 60 s delay. Two checks measured an error ratio of 0.51 and 0.56 against a limit of 0.02, so the rollout was aborted. The stable pods stayed at 5. The peak ratio is above the 10% a single canary pod would cause, because the release had already reached the 50% step when it was aborted.

![Canary at 20% with about 50% errors, then removed](images/bad-release-auto-rollback-dashboard.png)

### Node loss

| Time (UTC) | After the stop | Event |
|---|---|---|
| 02:43:32 | 0 s | Worker stopped |
| 02:44:26 | 54 s | Node `NotReady`, its pods leave the Service |
| 02:49:26 | 5 min 54 s | Pods evicted, 2 replacements created on the other worker |
| 02:49:28 | 5 min 56 s | All 5 pods Ready |

Kubernetes waits 300 s after a node becomes unreachable before it evicts its pods. Almost all of the recovery time is that wait. The replacement pods were Ready within 2 s because the image was already on the other worker.

During the run k6 sent 33,852 requests and 343 failed (1.01%), with 2,149 dropped iterations. The failures are requests to the dead pods before they left the Service. The dropped iterations are a load generator limit: the hung requests used up k6's 100 virtual users. The run also covers minutes before the stop, so the failures cannot be split exactly. Requests that succeeded had a p95 of 4.16 ms.

The stopped node also held Prometheus, Alertmanager, the Rollouts controller and metrics-server. There was no monitoring data during the incident, and Prometheus lost its history because it has no persistent volume.

### Traffic spike

The HPA targets 50% CPU of a 100m request, with 5 to 10 replicas. It scaled 5 to 9 pods 44 s after the spike began and to 10 pods 15 s later. Local `minReplicas` is 5 so that a 20% canary is exactly 1 pod, so this is a 5 to 10 scale-out. 10 is the maximum, so the HPA reached its cap. Latency stayed low throughout (spike p95 3.81 ms, maximum 11.39 ms), so the scale-out was driven by the CPU target and not by a latency problem.

![50 to 300 requests/s, 5 to 10 pods, 0% errors](images/traffic-spike-scale-out.png)

### Rebuild from Git

Timer started at `kind create cluster` on an empty cluster. Steps: cluster created (33 s), Argo CD installed with Helm and root application applied (2 min 25 s), app serving (5 min 34 s), all applications Synced and Healthy (6 min 10 s). The one hand-made object is the Grafana admin secret. The time depends on network speed because every image is pulled again.

![All 5 applications Healthy and Synced](images/argocd-applications-healthy.png)

## Summary on EKS

Cluster: `gitops-eks` in `eu-north-1` (Kubernetes 1.37, 2 x `c7i-flex.large`, public subnets, no NAT gateway). Load came from k6 on a laptop in Tunisia through the ALB, which adds about 85 ms to every latency below. Argo Rollouts shifted traffic with exact ALB weights. Measured on 2026-12-04.

| Drill | What was done | Result |
|---|---|---|
| Good release | New image shipped as a canary under 50 requests/s | Canary start to 100% in 2 min 2 s, analysis successful. 83 of 35,992 requests failed (0.23%), all ALB 503s in the minute of promotion |
| Bad release | `FAULT_ERROR_RATE=0.5` pushed to the config repository under 50 requests/s | Aborted automatically 90 s after the canary started, all traffic back on stable about 96 s after the start, peak 5xx ratio 22.4%. 698 of 23,999 requests failed (2.90%) |
| Node loss | `aws ec2 terminate-instances` on a node with 1 of 2 shop-api pods, under 50 requests/s | Replacement pod Ready 33 s after the termination, replacement node Ready 97 s. 343 of 35,062 requests failed (0.97%) |
| Traffic spike | 50 to 300 requests/s in 30 s, held 5 min | 2 to 6 pods, first scale-up 38 s after the spike began, all Ready 1 min 44 s, 0 failed of 109,501, spike p95 91.4 ms |
| Terraform | `terraform apply` and `terraform destroy` of all 46 resources (VPC, EKS cluster, load balancer controller role) | Apply 11 min 15 s (rebuild run), destroy 10 min 46 s and 11 min 20 s |
| Rebuild from Git | Everything destroyed, then recreated and bootstrapped from the repositories | App answering through the new ALB after about 22 min, with one manual certificate fix (about 5 min of the total) |
| Cost | AWS Billing console | Not measured yet |

## Details on EKS

### Bad release

The gate is the same as on kind: error ratio under 0.02 and p95 under 300 ms on the canary pods, every 30 s. The first run measured 0.504 and 0.506, the second 0.488 and 0.468, so both runs aborted after 90 s.

The first run took about 2 min 46 s before all traffic left the canary, not 90 s. Argo Rollouts patches the ALB Ingress to move the weights, and the API server rejected two patches with `x509: certificate signed by unknown authority`. The cause is the Load Balancer Controller chart: it generates a new webhook certificate on every render, so each Argo CD sync changes the certificate Secret and the webhook `caBundle`, and the running pod keeps the old certificate for a while. I think the pod picks up the new Secret after 1 to 2 minutes, but I did not prove it. The fix is `ignoreDifferences` on that Secret and on both webhook configurations, plus `RespectIgnoreDifferences=true`. The second run had no webhook errors and traffic was back on stable about 96 s after the start (Prometheus steps are 15 s, so plus or minus 15 s). Each run is one sample.

The peak 5xx ratio is a 30 s window at the 50% step: 27.6% in the first run, 22.4% in the second. The 12 min first run had 1,452 failed requests of 35,995 (4.03%), the 8 min second run 698 of 23,999 (2.90%).

![EKS canary with 50% errors, aborted after 90 s](images/eks-bad-release-auto-rollback-dashboard.png)

### Good release

The canary went through the 20% and 50% steps and reached 100% in 2 min 2 s. The analysis passed (error ratio 0, p95 0.0475 s, 6 checks). During the minute of promotion, 83 requests failed, which is 0.23% of the 12 min run. CloudWatch shows exactly 83 ALB-generated 503s in that minute and none from the app (0 target 5xx), so the app dashboard shows 0%. The cause is not proven. The likely one is a short gap while the ALB target groups move to the new pods. So this is not a zero-downtime release. The documented fix, not applied here, is Argo Rollouts target group verification plus readiness gates and a `preStop` delay.

![EKS good release, canary reaches 100%](images/eks-good-release-canary-dashboard.png)

### Node loss

I terminated the node that held 1 of 2 shop-api pods, and also Argo CD, the Load Balancer Controller, Prometheus and Grafana.

| Time (UTC) | After the termination | Event |
|---|---|---|
| 01:56:34 | 0 s | Node terminated |
| 01:56:36 | 2 s | Node `NotReady`, replacement pod created |
| 01:57:07 | 33 s | Replacement pod Ready, 2 of 2 replicas |
| 01:58:11 | 97 s | Replacement node Ready, 2 nodes again |

A terminated EC2 instance shuts down gracefully, so the kubelet marks the node `NotReady` within 2 s and evicts its pods at once. The default 300 s wait never applied, and this number must not be compared with the 5 min 56 s on kind, where `docker stop` looked like a silent crash. An abrupt failure such as a power cut would still wait 300 s. I did not test that on EKS.

343 of 35,062 requests failed (0.97%), matching CloudWatch exactly: 28 ALB 502s and 315 ALB 504s in the minutes 01:56 and 01:57, none from 01:58, and 0 app-side 5xx. The ALB kept sending half of the traffic to the dead pod until its health checks removed it. After the loss, both pods ended up on the surviving node and stayed there, because topology spread constraints are only enforced when a pod is scheduled. A descheduler would fix that and is out of scope. Prometheus lost its history because it has no persistent volume.

### Traffic spike

The HPA targets 50% CPU of a 100m request, with 2 to 10 replicas. It scaled 2 to 3 pods 38 s after the spike began, then 3 to 5 and 5 to 6. All 6 pods were Ready 1 min 44 s after the spike began. Each pod was Ready 2 s after it was created because the image was already on the node. The HPA settled at 6 (CPU 49% against the 50% target) and never needed the cap of 10. k6 sent 109,501 requests and none failed. Spike p95 was 91.4 ms and the maximum 238 ms, with about 85 ms of that being the network from Tunisia.

![EKS spike, 2 to 6 pods, 0% errors](images/eks-traffic-spike-scale-out.png)

### Rebuild from Git

All 46 AWS resources were destroyed first and checked empty, then recreated from the repositories. The start time was derived from the Terraform state file (last write 16:04:50Z minus the measured apply time), so it is accurate to about 5 s.

| Time (UTC) | After the start | Event |
|---|---|---|
| about 15:53:35 | 0 | `terraform apply` started |
| 16:04:50 | 11 min 15 s | Apply finished (46 resources) |
| 16:08:44 | 15 min 9 s | Argo CD installed, root application created (VPC ID edit, commit, push, kubeconfig and Grafana secret in between) |
| 16:15:48 | 22 min 13 s | First 200 from `/health` through the new ALB |

The hand-made objects were the `grafana-admin` secret, the new `vpcId` line in the config repository and one certificate fix. After the first sync, `shop-api` stayed degraded for about 5 minutes. The controller's serving certificate verified against its own Secret's CA but not against the CA in the webhook configurations, so every Service and Ingress creation was rejected. I patched the `caBundle` of all webhooks with the Secret's CA at about 16:14:08Z, and the ALB answered 100 s later. The cause of the mismatch at first creation is not proven. Without the fix the rebuild would probably have taken about 17 minutes (an estimate, not a measurement).

### Pod spread

After the spike scale-down both shop-api pods were on the same node, which would have turned the node-loss drill into an outage. The chart now has `topologySpreadConstraints` (max skew 1 on hostname, `DoNotSchedule`, `matchLabelKeys: rollouts-pod-template-hash` so each revision spreads on its own), enabled only in `envs/eks`. On kind the tainted control-plane node would count as an empty domain.

## How to repeat

- Load tests: `load-tests/steady-traffic.js` and `load-tests/traffic-spike.js`, run with `k6 run`.
- Bad release: set `faults.errorRate: 0.5` in `envs/local/shop-api/values.yaml` of the config repository, with k6 already running.
- Node loss: `docker stop gitops-local-worker2`.
- Rebuild: the bootstrap steps in the config repository README.
