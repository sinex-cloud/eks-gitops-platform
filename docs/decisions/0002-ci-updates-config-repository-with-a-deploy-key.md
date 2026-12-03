# 0002. CI updates the config repository with a deploy key

Status: accepted (2026-12-03)

## Context

After every build, the pipeline in `eks-gitops-platform` must commit the new image tag to `eks-gitops-platform-config`. The `GITHUB_TOKEN` that GitHub gives each workflow run can only reach the repository the workflow runs in.

## Decision

Create an SSH deploy key with write access to the config repository only. Store the private key as the secret `CONFIG_REPO_DEPLOY_KEY` in the platform repository. The pipeline commits as `github-actions[bot]`.

## Why

- A deploy key belongs to one repository, so a leaked key can touch nothing else.
- A personal access token acts as me across every repository I own. A deploy key does not depend on my account.
- The key can be revoked on its own in the settings of the config repository.
- Commits by `github-actions[bot]` show which changes were automated.

## Trade-offs

- The key does not expire, so it must be rotated by hand.
- It can write to the whole config repository, including the Argo CD Application files, and creating Applications is an admin-level action. A larger setup would split these files into a separate repository or require reviews on protected branches.
- A GitHub App would give short-lived tokens, but it is more setup than this project needs.
