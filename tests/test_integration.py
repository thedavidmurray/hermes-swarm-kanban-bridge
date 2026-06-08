"""End-to-end integration tests for the Kanban Bridge."""
import pytest
from unittest.mock import AsyncMock, MagicMock

from kanban_bridge.lifecycle import TaskState, Task, TaskLifecycle
from kanban_bridge.dispatcher import AgentDispatcher
from kanban_bridge.tracker import TaskTracker
from kanban_bridge.dashboard import Dashboard, StatusGateway
from kanban_bridge.exceptions import NoAgentAvailableError
from gateway_multiplex.config import RoutingConfig
from gateway_multiplex.multiplexer import GatewayMultiplexer


class TestEndToEnd:
    @pytest.fixture
    def agents(self):
        return [
            {
                "id": "hive",
                "performance": {"routine": 0.88, "code": 0.88, "status": 0.88},
                "cost": {"dollars_per_1m_tokens": 0.5},
                "categories": ["terminal", "file", "web", "skills", "todo", "memory"],
            },
            {
                "id": "kilo",
                "performance": {"routine": 0.92, "code": 0.92, "status": 0.92},
                "cost": {"dollars_per_1m_tokens": 3.0},
                "categories": ["terminal", "file", "web", "code"],
            },
        ]

    @pytest.fixture
    def gateway(self):
        config = RoutingConfig.load_from_dict({
            "agents": {
                "hive": {"channels": ["discord"], "work_types": ["status"]},
                "kilo": {"channels": ["discord"], "work_types": ["status"]},
            },
            "channels": {
                "discord": {"type": "discord", "fallback": None},
            },
        })
        channels = {"discord": MagicMock()}
        channels["discord"].send = AsyncMock(return_value=True)
        multiplexer = GatewayMultiplexer(config, channels)
        return StatusGateway(multiplexer)

    @pytest.fixture
    def bridge(self, agents, gateway):
        dispatcher = AgentDispatcher(agents=agents, cost_aware=True)
        tracker = TaskTracker(heartbeat_timeout=60.0)
        dashboard = Dashboard()
        lifecycle = TaskLifecycle(dispatcher=dispatcher, gateway=gateway, tracker=tracker, max_retries=1)
        return lifecycle, tracker, dashboard

    @pytest.mark.asyncio
    async def test_full_task_lifecycle(self, bridge):
        lifecycle, tracker, dashboard = bridge
        task = Task(id="e2e-1", title="End-to-end test", category="code")

        # Backlog -> Running
        task = await lifecycle.transition(task, TaskState.RUNNING)
        assert task.state == TaskState.RUNNING
        dashboard.update_task(task.id, task.assigned_agent, task.state.value)
        tracker.start_task(task.id, task.assigned_agent)
        tracker.record_heartbeat(task.id)

        # Running -> In Progress
        task = await lifecycle.transition(task, TaskState.IN_PROGRESS)
        assert task.state == TaskState.IN_PROGRESS
        dashboard.update_task(task.id, task.assigned_agent, task.state.value)

        # Simulate output
        tracker.record_output(task.id, stdout="build ok", stderr="")
        run = tracker.get_run(task.id)
        assert run.output.stdout == ["build ok"]

        # In Progress -> Done
        task = await lifecycle.transition(task, TaskState.DONE)
        assert task.state == TaskState.DONE
        tracker.mark_completed(task.id, return_code=0)
        dashboard.update_task(task.id, task.assigned_agent, task.state.value)

        assert dashboard.completion_rate() == 1.0
        assert len(dashboard.active_tasks()) == 0

    @pytest.mark.asyncio
    async def test_failed_task_with_fallback(self, bridge):
        lifecycle, tracker, dashboard = bridge
        task = Task(id="e2e-2", title="Failing task", category="code")

        # Backlog -> Running
        task = await lifecycle.transition(task, TaskState.RUNNING)
        dashboard.update_task(task.id, task.assigned_agent, task.state.value)
        tracker.start_task(task.id, task.assigned_agent)

        # Running -> In Progress
        task = await lifecycle.transition(task, TaskState.IN_PROGRESS)
        dashboard.update_task(task.id, task.assigned_agent, task.state.value)

        # In Progress -> Failed (should retry once)
        task = await lifecycle.transition(task, TaskState.FAILED)
        assert task.state == TaskState.RUNNING
        assert task.retry_count == 1
        assert task.assigned_agent is not None
        dashboard.update_task(task.id, task.assigned_agent, task.state.value)
        tracker.start_task(task.id, task.assigned_agent)

        # Retry -> Done
        task = await lifecycle.transition(task, TaskState.IN_PROGRESS)
        task = await lifecycle.transition(task, TaskState.DONE)
        tracker.mark_completed(task.id, return_code=0)
        dashboard.update_task(task.id, task.assigned_agent, task.state.value)

        assert dashboard.completion_rate() == 1.0

    @pytest.mark.asyncio
    async def test_no_agent_available(self, bridge):
        lifecycle, tracker, dashboard = bridge
        # Empty agents
        lifecycle.dispatcher = AgentDispatcher(agents=[], cost_aware=True)
        task = Task(id="e2e-3", title="No agent task")
        with pytest.raises(NoAgentAvailableError):
            await lifecycle.transition(task, TaskState.RUNNING)

    @pytest.mark.asyncio
    async def test_gateway_delivery_failure(self, bridge):
        lifecycle, tracker, dashboard = bridge
        # Replace gateway with one that always fails
        bad_config = RoutingConfig.load_from_dict({
            "agents": {
                "hive": {"channels": ["discord"], "work_types": ["status"]},
            },
            "channels": {
                "discord": {"type": "discord", "fallback": None},
            },
        })
        bad_channels = {"discord": MagicMock()}
        bad_channels["discord"].send = AsyncMock(return_value=False)
        bad_multiplexer = GatewayMultiplexer(bad_config, bad_channels)
        lifecycle.gateway = StatusGateway(bad_multiplexer)

        task = Task(id="e2e-4", title="Gateway fail", category="code")
        # Should still succeed locally even if gateway delivery fails
        task = await lifecycle.transition(task, TaskState.RUNNING)
        assert task.state == TaskState.RUNNING

    @pytest.mark.asyncio
    async def test_multiple_tasks(self, bridge):
        lifecycle, tracker, dashboard = bridge
        for i in range(3):
            task = Task(id=f"multi-{i}", title=f"Task {i}", category="routine")
            task = await lifecycle.transition(task, TaskState.RUNNING)
            task = await lifecycle.transition(task, TaskState.IN_PROGRESS)
            task = await lifecycle.transition(task, TaskState.DONE)
            tracker.mark_completed(task.id, return_code=0)
            dashboard.update_task(task.id, task.assigned_agent, task.state.value)

        assert dashboard.completion_rate() == 1.0
        overview = dashboard.task_states_overview()
        assert overview["Done"] == 3
