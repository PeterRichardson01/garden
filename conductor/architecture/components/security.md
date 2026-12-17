# Security gates

## Purpose

Detect staged secrets and known vulnerabilities in pinned development tools.

## Responsibilities

Configure Gitleaks for local pre-commit scans and a GitHub Actions workflow
for secret and dependency checks.

## Key interfaces

The installed pre-commit hook scans staged content; the workflow runs on
pushes and pull requests.

## Depends on / Used by

Uses pinned Gitleaks, GitHub Actions, and pip-audit; used by contributors
and CI.

## Code paths

- `.pre-commit-config.yaml`
- `.github/workflows/security.yml`
- `.gitignore`
- `requirements-dev.txt`

## Gotchas

Gitleaks can scan only inspectable content; the pip-audit command excludes
transitive dependencies. Hosted workflow execution was not verified locally.
