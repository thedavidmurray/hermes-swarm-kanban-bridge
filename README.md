# Hermes Swarm Kanban Bridge

Bridges Hermes Kanban to multi-agent dispatch via cost-aware routing, gateway multiplexing, and swarm profile-driven agent selection.

## Issue Triage GitHub Action

This repo also ships an **Issue Triage GitHub Action** (`.github/workflows/issue-triage.yml`). It automatically labels newly opened, reopened, or re-labeled issues with either `ready to implement` or `needs discussion`, using a simple read-only heuristic on the issue title/body. The required labels are defined in `.github/labels.yml` and are auto-created on first run.

See [docs/issue-triage-action.md](docs/issue-triage-action.md) for full usage and configuration instructions for other repos.

## Architecture

- `kanban_bridge/lifecycle.py` – Kanban state machine (`TaskState`) and `TaskLifecycle` that spawns agents when a task enters **Running**, handles retries, and sends gateway status updates.
- `kanban_bridge/dispatcher.py` – `AgentDispatcher` that wraps `dispatch.router` for cheapest-capable agent selection, plus `ProfileRegistry` that reads swarm profile YAMLs.
- `kanban_bridge/tracker.py` – `TaskTracker` that monitors heartbeats, captures stdout/stderr, and tracks completion.
- `kanban_bridge/dashboard.py` – `Dashboard` for active tasks, agent assignments, and completion rates; `StatusGateway` thin-wrapper over `GatewayMultiplexer`.
- `kanban_bridge/exceptions.py` – Custom exceptions used throughout the bridge.

## Integration points

- **Cost optimizer** (`dispatch.scorer`, `dispatch.router`) – imported from `/tmp/opportunity-3-cost-optimizer/dispatch/`.
- **Gateway multiplex** (`gateway_multiplex.router`, `gateway_multiplex.multiplexer`) – imported from `/tmp/opportunity-5-gateway-multiplex/gateway_multiplex/`.
- **Swarm profiles** – `ProfileRegistry` reads configs from `/tmp/opportunity-1-swarm-profiles/profiles/`.

## Running tests

```bash
cd /tmp/opportunity-2-kanban-bridge
python3 -m pytest tests/ -v --cov=kanban_bridge --cov-fail-under=80
```

## Requirements

- Python 3.11+
- pytest, pytest-asyncio
- PyYAML
