# 0003. App-of-apps instead of ApplicationSet

Status: accepted (2026-12-03)

## Context

Argo CD must deploy several applications into one cluster per environment: shop-api, metrics-server and, later, Argo Rollouts and the monitoring stack. After a one-time install, nothing should be applied by hand.

## Decision

Use one root Application per environment (`bootstrap/<env>/root.yaml`). It watches `apps/<env>/`, where each application has its own Application file.

## Why

- One file applied by hand bootstraps the whole cluster. The rebuild drill measures exactly this.
- Each application is a plain, readable file. Adding an application is a new file and a commit, and removing one is a deleted file.
- It fits the scale: one cluster per environment and about five applications.

## Trade-offs

- The Argo CD documentation recommends ApplicationSets for bootstrapping and lists app-of-apps as the alternative. ApplicationSets pay off with many clusters, and I would switch for a fleet.
- Creating Applications is an admin-level action. Anyone who can push to the config repository can deploy anything to the cluster, including the CI deploy key (decision 0002).
- Deleting a file from `apps/<env>/` deletes the application and its resources, because pruning and the deletion finalizer are on.
