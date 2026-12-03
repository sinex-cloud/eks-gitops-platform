# 0004. SLO-gated canary releases

Status: accepted (2026-12-03)

## Context

A release should reach all users only if it is healthy, and a bad release should be undone without a person watching. The service has one reliability goal (the SLO), and the release process has to use the same numbers.

## Decision

- **SLO:** 99% of requests succeed (not a 5xx) in under 300 ms. The error budget is 1%.
- **Alert:** `ShopApiErrorBudgetFastBurn` fires when the error ratio is above 14.4 times the budget (14.4%) over both 1 hour and 5 minutes, for 2 minutes. The two windows together ignore short spikes and old incidents.
- **Canary:** Argo Rollouts releases each version at 20%, pauses 60 s, goes to 50%, pauses 60 s, then goes to 100%.
- **Gate:** while the canary runs, an AnalysisTemplate queries Prometheus every 30 s, after a 60 s delay, for the canary pods only (selected by `rollouts-pod-template-hash`). The release is aborted after 2 failed checks. Pass conditions: error ratio under 2% and p95 latency under 300 ms.

## Why

- The latency threshold in the gate and in the SLO is one value (`slo.latencySeconds`), so the release gate cannot drift from the goal.
- The gate looks at the canary pods only. Metrics for all pods would hide a bad canary behind 4 healthy pods.
- The gate threshold (2%) is above the SLO budget (1%). A single canary pod serves about 10 requests per second, and a 1 minute window of that is a small sample.
- Measured locally under 50 requests per second:
  - Good release: canary start to 100% in 2 min 26 s.
  - Bad release (`FAULT_ERROR_RATE=0.5`): aborted 90 s after the canary started. The gate measured 0.51 and 0.56 on the canary against a limit of 0.02. The peak user-facing 5xx ratio was 20.9%, because the release had just reached the 50% step.

## Trade-offs

- **The gate fails open without traffic.** The queries end in `or vector(0)`, so "no requests" counts as healthy. In one drill k6 was not running, the canary received no requests, and the bad version reached 100%. The gate only protects when traffic reaches the canary. The fix is a third check that requires a minimum request count, which I have not added.
- **Local canary traffic follows pod count.** Without a traffic router, 1 canary pod of 5 gets about 20% of requests. On EKS the ALB gives exact weights.
- **The burn-rate alert did not fire in the unguarded run.** The 5 minute ratio peaked at 51.9%, but the 1 hour ratio peaked at 11.7%, below 14.4%. The version ran about 5 minutes. The alert is meant for sustained burn, so this is expected, and I have not shown it firing.
- **The p95 panel cannot read below about 47 ms.** The smallest histogram bucket is 50 ms. The real p95 is about 4 ms (k6). The gate only compares p95 with 300 ms, and a 0.3 s bucket exists, so it is not affected.
- **Requests that never reach the app are invisible to these metrics.** During the node loss drill k6 counted connection resets and timeouts (1.01% of requests) that the app did not record.
