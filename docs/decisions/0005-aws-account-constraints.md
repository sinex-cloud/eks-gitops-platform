# 0005. AWS account constraints: no OIDC, GHCR instead of ECR

Status: accepted (2026-12-03)

## Context

The plan was for GitHub Actions to sign in to AWS with short-lived OIDC tokens and push images to ECR. The AWS account is the "new experience" account on the Free plan: Builder ID sign-in, no root user, $100 of credits plus two $20 credits, and I decided not to add a payment card or pay for anything.

## Decision

- Stay on the Free plan, in `eu-north-1`, the only region the account allows.
- Publish images to GHCR (public) from CI and let the cluster pull them without credentials.
- Run Terraform from my laptop with the temporary credentials that `aws login` issues. Create no access keys.
- Give CI no AWS access.

## Why

- **IAM identity providers are blocked.** The account's managed policy denies the provider actions, and the console shows "Feature unavailable" on the identity providers page. Without an OIDC provider, GitHub Actions cannot assume a role. The same restriction rules out IRSA (IAM roles for service accounts) on EKS.
- **Lifting the block needs a Paid Plan.** Activating the advanced features requires upgrading, which means adding a card. I declined.
- **GHCR works without AWS.** The built-in `GITHUB_TOKEN` pushes to it, and a public image needs no pull credentials on kind or EKS.
- **Short-lived credentials are the safest option left.** `aws login` credentials expire, so nothing long-lived can leak.

## Trade-offs

- The CI pipeline cannot show the OIDC pattern, which is a common interview topic. I can explain it, but I did not build it.
- Temporary credentials expired once in the middle of work and must be renewed before long operations and before `terraform destroy`.
- Only the registry and the CI login step would change on a paid account.
