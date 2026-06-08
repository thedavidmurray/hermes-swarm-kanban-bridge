"""Simple status dashboard for active tasks, agents, and completion rates."""

from dataclasses import dataclass, field
from typing import Optional, Dict, List

from gateway_multiplex.multiplexer import GatewayMultiplexer


@dataclass
class TaskStatus:
    """Snapshot of a task for dashboard display."""

    task_id: str
    agent_id: Optional[str]
    state: str
    completed: bool = False


class Dashboard:
    """Aggregates task status into a simple dashboard view."""

    def __init__(self):
        self._tasks: Dict[str, TaskStatus] = {}

    def update_task(self, task_id: str, agent_id: Optional[str], state: str) -> None:
        """Record or update a task's current state."""
        self._tasks[task_id] = TaskStatus(
            task_id=task_id,
            agent_id=agent_id,
            state=state,
            completed=state in {"Done", "Failed"},
        )

    def active_tasks(self) -> List[TaskStatus]:
        """Return tasks that are not yet completed."""
        return [t for t in self._tasks.values() if not t.completed]

    def completion_rate(self) -> float:
        """Return the fraction of tasks that are completed (Done or Failed)."""
        if not self._tasks:
            return 0.0
        completed = sum(1 for t in self._tasks.values() if t.completed)
        return completed / len(self._tasks)

    def agent_assignment_counts(self) -> Dict[str, int]:
        """Return a mapping of agent_id -> number of tracked tasks."""
        counts: Dict[str, int] = {}
        for t in self._tasks.values():
            aid = t.agent_id or "unassigned"
            counts[aid] = counts.get(aid, 0) + 1
        return counts

    def task_states_overview(self) -> Dict[str, int]:
        """Return a histogram of task states."""
        overview: Dict[str, int] = {}
        for t in self._tasks.values():
            overview[t.state] = overview.get(t.state, 0) + 1
        return overview


class StatusGateway:
    """Thin wrapper around GatewayMultiplexer for status update delivery."""

    def __init__(self, multiplexer: GatewayMultiplexer):
        self.multiplexer = multiplexer

    async def send_status(self, agent: str, title: str, payload: dict) -> None:
        """Send a status update via the multiplexed gateway.

        Non-blocking: delivery failures are swallowed so the lifecycle
        is not held up by a flaky channel.
        """
        try:
            await self.multiplexer.send(agent, payload)
        except Exception:
            # Swallow delivery errors to avoid breaking the lifecycle.
            pass
