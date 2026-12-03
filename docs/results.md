# Results

Every number below was measured on a local kind cluster (`gitops-local`: 1 control plane and 2 workers) on 2026-12-03. Load came from k6 against `localhost:8080`. EKS results and the AWS cost are not measured yet.

## Summary

| Drill | What was done | Result |
|---|---|---|
| Push to running pods | Code change pushed to `main`, built by CI, deployed by Argo CD | New pods running 5 min 4 s after the push (CI plus the Argo CD Git poll, default 3 min) |
| Good release | New image shipped as a canary under 50 requests/s | Canary start to 100% in 2 min 26 s, analysis successful |
| Bad release | `FAULT_ERROR_RATE=0.5` pushed to the config repository under 50 requests/s | Aborted automatically 90 s after the canary started, peak user-facing 5xx ratio 20.9% |
| Node loss | `docker stop` of a worker with 2 of 5 pods on it, under 50 requests/s | All 5 pods Ready again 5 min 56 s after the stop, 1.01% of requests failed during the 12 min run |
| Traffic spike | 50 to 300 requests/s in 30 s, held 5 min | 5 to 10 pods, all Ready 60 s after the spike began, p95 3.81 ms, 0 failed requests |
| Rebuild from Git | Cluster deleted, recreated, Argo CD bootstrapped | App serving after 5 min 34 s, all 5 applications Synced and Healthy after 6 min 10 s |
| Cost | AWS Billing console | Not measured yet (milestone 4) |

## Details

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

## How to repeat

- Load tests: `load-tests/steady-traffic.js` and `load-tests/traffic-spike.js`, run with `k6 run`.
- Bad release: set `faults.errorRate: 0.5` in `envs/local/shop-api/values.yaml` of the config repository, with k6 already running.
- Node loss: `docker stop gitops-local-worker2`.
- Rebuild: the bootstrap steps in the config repository README.
