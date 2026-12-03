# 0001. Separate code and config repositories

Status: accepted (2026-12-03)

## Context

Two kinds of change happen to this system. Developers change application code, and releases change what runs in the cluster. After every build, CI must record the new image tag, and Argo CD must read the desired state of the cluster.

## Decision

Use two repositories:

- `eks-gitops-platform` holds code: the application, infrastructure and the CI pipeline.
- `eks-gitops-platform-config` holds the desired state of the cluster: the Helm chart and the values for each environment.

CI writes only to the config repository, using a deploy key that has write access to that one repository. Argo CD reads only the config repository.

## Why

The Argo CD documentation (Best Practices) recommends this split, for these reasons:

- A config-only change, such as a new replica count, does not trigger a code build.
- The config repository has a clean audit log: every commit is one change to the cluster, so a rollback is a `git revert`.
- CI pushes the new image tag to a different repository from the one that triggers it, so it cannot start an endless loop of builds.
- Access is separate. The deploy key can write to the config repository only, so that key cannot touch the code repository.

## Trade-offs

- A release touches two repositories, so a change to the chart and a change to the app cannot be reviewed in one pull request.
- There are two repositories to keep documented.
