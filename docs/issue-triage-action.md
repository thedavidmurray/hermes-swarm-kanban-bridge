# Issue Triage Action Documentation

This document provides a concise guide for contributors to enable and configure the **Issue Triage** GitHub Action in any Edgeless OSS repository.

## Overview
The Issue Triage Action automatically labels newly opened, reopened, or labeled issues with one of two predefined labels:

- `ready to implement`
- `needs discussion`

It is a **read‑only** triage workflow: it does not modify code or merge PRs. The action only requires minimal repository permissions:

```yaml
permissions:
  issues: write   # to add labels
  contents: read  # to read repository files
```

## Trigger Events
The workflow is triggered on the following GitHub issue events:

- `opened`
- `reopened`
- `labeled`

## Required Labels
Two labels must exist in the repository:

1. **ready to implement** – indicates the issue is ready for implementation.
2. **needs discussion** – indicates the issue requires further discussion before work can begin.

The workflow includes a job (`ensure-labels`) that creates these labels if they are missing, using `actions/github-script`.

## How the Action Works
1. **ensure-labels** – Checks for the required labels and creates them if they do not exist.
2. **triage** – Runs a simple heuristic based on the issue title and body:
   - If the title or body contains keywords like `bug` or `question`, the issue is labeled `needs discussion`.
   - Otherwise, the issue is labeled `ready to implement`.

You can customize the heuristic by editing the `triage` job script in `.github/workflows/issue-triage.yml`.

## Enabling the Action in a New Repository
1. **Copy the workflow file**
   ```bash
   cp <path-to-this-repo>/.github/workflows/issue-triage.yml .github/workflows/
   ```
2. **Ensure the required labels exist** – the workflow will create them automatically on first run.
3. **Commit and push** the changes.
4. **Verify** the action runs by opening a test issue and checking the **Actions** tab.

## Customization
- **Heuristic** – Modify the JavaScript in the `triage` step to add more sophisticated logic.
- **Labels** – Change the label names or add additional ones by editing the `ensure-labels` script.
- **Permissions** – Adjust the `permissions` block if your repository requires different scopes.

## Reference Files
- Workflow definition: `.github/workflows/issue-triage.yml`
- Labels definition (auto‑created): `ready to implement`, `needs discussion`

By following this guide, a contributor unfamiliar with the setup can enable the triage workflow in a new repository with minimal effort.
