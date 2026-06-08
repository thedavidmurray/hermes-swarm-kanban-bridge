"""Task tracker: heartbeat monitoring, stdout/stderr capture, completion tracking."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional

from kanban_bridge.exceptions import HeartbeatTimeoutError


@dataclass
class AgentOutput:
    """Captured output for a single agent run."""

    stdout: List[str] = field(default_factory=list)
    stderr: List[str] = field(default_factory=list)
    return_code: Optional[int] = None


@dataclass
class AgentRun:
    """State of a single agent execution."""

    task_id: str
    agent_id: str
    started_at: datetime = field(default_factory=datetime.now)
    heartbeat_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    status: str = "running"
    output: AgentOutput = field(default_factory=AgentOutput)


class TaskTracker:
    """Tracks running agents via heartbeats and output capture."""

    def __init__(self, heartbeat_timeout: float = 30.0):
        self._runs: dict[str, AgentRun] = {}
        self.heartbeat_timeout = heartbeat_timeout

    def start_task(self, task_id: str, agent_id: str) -> None:
        """Begin tracking a new agent run."""
        self._runs[task_id] = AgentRun(task_id=task_id, agent_id=agent_id)

    def record_heartbeat(self, task_id: str) -> None:
        """Record a heartbeat for the given task."""
        run = self._runs.get(task_id)
        if run:
            run.heartbeat_at = datetime.now()

    def record_output(self, task_id: str, stdout: str = "", stderr: str = "") -> None:
        """Append stdout / stderr lines to the run's output."""
        run = self._runs.get(task_id)
        if run:
            if stdout:
                run.output.stdout.append(stdout)
            if stderr:
                run.output.stderr.append(stderr)

    def mark_completed(self, task_id: str, return_code: int = 0) -> None:
        """Mark a run as completed or failed."""
        run = self._runs.get(task_id)
        if run is None:
            return
        run.completed_at = datetime.now()
        run.output.return_code = return_code
        run.status = "completed" if return_code == 0 else "failed"

    def is_alive(self, task_id: str) -> bool:
        """Return True if the agent has heartbeated within the timeout."""
        run = self._runs.get(task_id)
        if run is None or run.status != "running":
            return False
        if run.heartbeat_at is None:
            # Grace period from start
            return (datetime.now() - run.started_at).total_seconds() < self.heartbeat_timeout
        return (datetime.now() - run.heartbeat_at).total_seconds() < self.heartbeat_timeout

    def get_run(self, task_id: str) -> Optional[AgentRun]:
        """Return the AgentRun for a task, or None."""
        return self._runs.get(task_id)

    def all_runs(self) -> List[AgentRun]:
        """Return all tracked runs."""
        return list(self._runs.values())

    async def check_heartbeat(self, task_id: str) -> None:
        """Raise HeartbeatTimeoutError if the agent is not alive."""
        if not self.is_alive(task_id):
            raise HeartbeatTimeoutError(f"Heartbeat timeout for task {task_id}")
