"""Tests for the Kanban task lifecycle state machine."""
import pytest
from datetime import datetime

from kanban_bridge.lifecycle import TaskState, Task, TaskLifecycle
from kanban_bridge.exceptions import TaskTransitionError


class TestTaskState:
    def test_states_exist(self):
        assert TaskState.BACKLOG.value == "Backlog"
        assert TaskState.RUNNING.value == "Running"
        assert TaskState.IN_PROGRESS.value == "In Progress"
        assert TaskState.DONE.value == "Done"
        assert TaskState.FAILED.value == "Failed"
        assert TaskState.BLOCKED.value == "Blocked"

    def test_valid_transitions(self):
        assert TaskState.BACKLOG.can_transition_to(TaskState.RUNNING)
        assert TaskState.RUNNING.can_transition_to(TaskState.IN_PROGRESS)
        assert TaskState.IN_PROGRESS.can_transition_to(TaskState.DONE)
        assert TaskState.IN_PROGRESS.can_transition_to(TaskState.FAILED)
        assert TaskState.IN_PROGRESS.can_transition_to(TaskState.BLOCKED)
        assert TaskState.FAILED.can_transition_to(TaskState.RUNNING)
        assert TaskState.BLOCKED.can_transition_to(TaskState.RUNNING)

    def test_invalid_transitions(self):
        assert not TaskState.BACKLOG.can_transition_to(TaskState.DONE)
        assert not TaskState.BACKLOG.can_transition_to(TaskState.IN_PROGRESS)
        assert not TaskState.RUNNING.can_transition_to(TaskState.DONE)
        assert not TaskState.RUNNING.can_transition_to(TaskState.BLOCKED)
        assert not TaskState.DONE.can_transition_to(TaskState.RUNNING)


class TestTask:
    def test_task_defaults(self):
        task = Task(id="t1", title="Test")
        assert task.state == TaskState.BACKLOG
        assert task.retry_count == 0
        assert task.max_retries == 2
        assert task.assigned_agent is None
        assert task.completed_at is None
        assert task.category == "routine"

    def test_to_dict(self):
        task = Task(id="t1", title="Fix bug", category="code")
        d = task.to_dict()
        assert d["category"] == "code"
        assert d["title"] == "Fix bug"


class TestTaskLifecycle:
    @pytest.fixture
    def lifecycle(self, sample_agents, gateway_multiplexer):
        from kanban_bridge.dispatcher import AgentDispatcher
        from kanban_bridge.dashboard import StatusGateway

        dispatcher = AgentDispatcher(agents=sample_agents, cost_aware=True)
        gateway = StatusGateway(gateway_multiplexer)
        return TaskLifecycle(dispatcher=dispatcher, gateway=gateway, max_retries=2)

    @pytest.mark.asyncio
    async def test_transition_to_running_spawns_agent(self, lifecycle):
        task = Task(id="t1", title="Fix bug", category="code")
        new_task = await lifecycle.transition(task, TaskState.RUNNING)
        assert new_task.state == TaskState.RUNNING
        assert new_task.assigned_agent is not None
        # Cheapest capable agent for code should be hive or scribe (both $0.5)
        assert new_task.assigned_agent in {"hive", "scribe"}

    @pytest.mark.asyncio
    async def test_invalid_transition_raises(self, lifecycle):
        task = Task(id="t1", title="Test")
        with pytest.raises(TaskTransitionError):
            await lifecycle.transition(task, TaskState.DONE)

    @pytest.mark.asyncio
    async def test_running_to_in_progress(self, lifecycle):
        task = Task(id="t1", title="Test", state=TaskState.RUNNING, assigned_agent="hive")
        new_task = await lifecycle.transition(task, TaskState.IN_PROGRESS)
        assert new_task.state == TaskState.IN_PROGRESS

    @pytest.mark.asyncio
    async def test_in_progress_to_done(self, lifecycle):
        task = Task(id="t1", title="Test", state=TaskState.IN_PROGRESS, assigned_agent="hive")
        new_task = await lifecycle.transition(task, TaskState.DONE)
        assert new_task.state == TaskState.DONE
        assert new_task.completed_at is not None

    @pytest.mark.asyncio
    async def test_in_progress_to_failed_triggers_retry(self, lifecycle):
        task = Task(id="t1", title="Test", state=TaskState.IN_PROGRESS, assigned_agent="hive", retry_count=0)
        new_task = await lifecycle.transition(task, TaskState.FAILED)
        # Should retry -> back to RUNNING with a different agent
        assert new_task.state == TaskState.RUNNING
        assert new_task.retry_count == 1
        assert new_task.assigned_agent is not None
        assert new_task.assigned_agent != "hive"

    @pytest.mark.asyncio
    async def test_max_retries_exceeded(self, lifecycle):
        task = Task(
            id="t1", title="Test", state=TaskState.IN_PROGRESS, assigned_agent="hive", retry_count=2, max_retries=2
        )
        new_task = await lifecycle.transition(task, TaskState.FAILED)
        assert new_task.state == TaskState.FAILED
        assert new_task.retry_count == 2

    @pytest.mark.asyncio
    async def test_blocked_to_running(self, lifecycle):
        task = Task(id="t1", title="Test", state=TaskState.BLOCKED, assigned_agent="hive")
        new_task = await lifecycle.transition(task, TaskState.RUNNING)
        assert new_task.state == TaskState.RUNNING

    @pytest.mark.asyncio
    async def test_gateway_notification_on_transition(self, lifecycle, gateway_multiplexer):
        task = Task(id="t1", title="Test", state=TaskState.IN_PROGRESS, assigned_agent="hive")
        await lifecycle.transition(task, TaskState.DONE)
        # The gateway multiplexer should have been called at least once
        assert gateway_multiplexer.fallback_router.channels["discord"].send.called

    @pytest.mark.asyncio
    async def test_lifecycle_without_gateway(self, sample_agents):
        from kanban_bridge.dispatcher import AgentDispatcher

        dispatcher = AgentDispatcher(agents=sample_agents, cost_aware=True)
        lifecycle = TaskLifecycle(dispatcher=dispatcher, gateway=None)
        task = Task(id="t1", title="Test")
        new_task = await lifecycle.transition(task, TaskState.RUNNING)
        assert new_task.state == TaskState.RUNNING
