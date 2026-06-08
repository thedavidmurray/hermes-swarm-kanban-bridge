"""Kanban task lifecycle state machine with agent spawning and retry logic."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional

from kanban_bridge.exceptions import TaskTransitionError, AgentSpawnError
from kanban_bridge.dispatcher import AgentDispatcher
from kanban_bridge.tracker import TaskTracker
from kanban_bridge.dashboard import StatusGateway


class TaskState(Enum):
    """Kanban states used by the bridge."""

    BACKLOG = "Backlog"
    RUNNING = "Running"
    IN_PROGRESS = "In Progress"
    DONE = "Done"
    FAILED = "Failed"
    BLOCKED = "Blocked"

    def can_transition_to(self, other: "TaskState") -> bool:
        """Return True if a direct transition to *other* is allowed."""
        allowed = {
            TaskState.BACKLOG: {TaskState.RUNNING},
            TaskState.RUNNING: {TaskState.IN_PROGRESS},
            TaskState.IN_PROGRESS: {TaskState.DONE, TaskState.FAILED, TaskState.BLOCKED},
            TaskState.FAILED: {TaskState.RUNNING},
            TaskState.BLOCKED: {TaskState.RUNNING},
        }
        return other in allowed.get(self, set())


@dataclass
class Task:
    """A Kanban task tracked by the bridge."""

    id: str
    title: str
    state: TaskState = TaskState.BACKLOG
    assigned_agent: Optional[str] = None
    retry_count: int = 0
    max_retries: int = 2
    created_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    category: str = "routine"

    def to_dict(self) -> dict:
        """Convert to a dict compatible with ``dispatch.router.route``."""
        return {"category": self.category, "title": self.title}


class TaskLifecycle:
    """Orchestrates Kanban state transitions, agent spawning, and retry."""

    def __init__(
        self,
        dispatcher: Optional[AgentDispatcher] = None,
        gateway: Optional[StatusGateway] = None,
        tracker: Optional[TaskTracker] = None,
        max_retries: int = 2,
    ):
        self.dispatcher = dispatcher
        self.gateway = gateway
        self.tracker = tracker
        self.max_retries = max_retries

    async def _notify_status(self, task: Task, message: str) -> None:
        """Send a non-blocking status update via the gateway multiplexer."""
        if self.gateway is None:
            return
        payload = {
            "title": message,
            "task_id": task.id,
            "state": task.state.value,
            "work_type": "status",
        }
        try:
            await self.gateway.send_status(
                agent=task.assigned_agent or "unknown",
                title=message,
                payload=payload,
            )
        except Exception:
            # Swallow so lifecycle is not blocked by delivery issues.
            pass

    async def transition(self, task: Task, new_state: TaskState) -> Task:
        """Transition *task* to *new_state*, spawning agents or retrying as needed.

        Raises:
            TaskTransitionError: If the transition is invalid.
            AgentSpawnError: If no dispatcher is configured when spawning is required.
        """
        if not task.state.can_transition_to(new_state):
            raise TaskTransitionError(
                f"Invalid transition from {task.state.value} to {new_state.value}"
            )

        if new_state == TaskState.RUNNING:
            if self.dispatcher is None:
                raise AgentSpawnError("No dispatcher configured")
            agent_id = await self.dispatcher.dispatch(task.to_dict())
            task.assigned_agent = agent_id
            task.state = TaskState.RUNNING
            if self.tracker is not None:
                self.tracker.start_task(task.id, agent_id)
            await self._notify_status(task, f"Task {task.id} started")

        elif new_state == TaskState.FAILED:
            if task.retry_count < task.max_retries:
                if self.dispatcher is None:
                    raise AgentSpawnError("No dispatcher configured")
                agent_id = await self.dispatcher.dispatch_with_fallback(
                    task.to_dict(), exclude=[task.assigned_agent] if task.assigned_agent else []
                )
                task.assigned_agent = agent_id
                task.retry_count += 1
                task.state = TaskState.RUNNING
                if self.tracker is not None:
                    self.tracker.start_task(task.id, agent_id)
                await self._notify_status(task, f"Task {task.id} retrying with agent {agent_id}")
            else:
                task.state = TaskState.FAILED
                if self.tracker is not None:
                    self.tracker.mark_completed(task.id, return_code=1)
                await self._notify_status(task, f"Task {task.id} failed permanently")

        else:
            task.state = new_state
            if new_state == TaskState.DONE:
                task.completed_at = datetime.now()
                if self.tracker is not None:
                    self.tracker.mark_completed(task.id, return_code=0)
                await self._notify_status(task, f"Task {task.id} completed")
            elif new_state == TaskState.IN_PROGRESS:
                await self._notify_status(task, f"Task {task.id} in progress")

        return task
