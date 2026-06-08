"""Tests for the status dashboard."""
import pytest
from kanban_bridge.dashboard import Dashboard, TaskStatus


class TestDashboard:
    @pytest.fixture
    def dashboard(self):
        return Dashboard()

    def test_empty_dashboard(self, dashboard):
        assert dashboard.active_tasks() == []
        assert dashboard.completion_rate() == 0.0
        assert dashboard.agent_assignment_counts() == {}

    def test_update_task(self, dashboard):
        dashboard.update_task("t1", "hive", "Running")
        active = dashboard.active_tasks()
        assert len(active) == 1
        assert active[0].task_id == "t1"
        assert active[0].agent_id == "hive"
        assert active[0].state == "Running"
        assert active[0].completed is False

    def test_task_marked_done(self, dashboard):
        dashboard.update_task("t1", "hive", "Running")
        dashboard.update_task("t1", "hive", "Done")
        active = dashboard.active_tasks()
        assert len(active) == 0
        assert dashboard.completion_rate() == 1.0

    def test_task_marked_failed(self, dashboard):
        dashboard.update_task("t1", "hive", "Running")
        dashboard.update_task("t1", "hive", "Failed")
        active = dashboard.active_tasks()
        assert len(active) == 0
        assert dashboard.completion_rate() == 1.0

    def test_completion_rate_partial(self, dashboard):
        dashboard.update_task("t1", "hive", "Done")
        dashboard.update_task("t2", "kilo", "Running")
        dashboard.update_task("t3", "scribe", "Failed")
        assert dashboard.completion_rate() == 2 / 3

    def test_agent_assignment_counts(self, dashboard):
        dashboard.update_task("t1", "hive", "Running")
        dashboard.update_task("t2", "hive", "In Progress")
        dashboard.update_task("t3", "kilo", "Done")
        counts = dashboard.agent_assignment_counts()
        assert counts["hive"] == 2
        assert counts["kilo"] == 1

    def test_task_states_overview(self, dashboard):
        dashboard.update_task("t1", "hive", "Running")
        dashboard.update_task("t2", "hive", "In Progress")
        dashboard.update_task("t3", "kilo", "Done")
        dashboard.update_task("t4", "scribe", "Failed")
        overview = dashboard.task_states_overview()
        assert overview["Running"] == 1
        assert overview["In Progress"] == 1
        assert overview["Done"] == 1
        assert overview["Failed"] == 1

    def test_dashboard_with_none_agent(self, dashboard):
        dashboard.update_task("t1", None, "Backlog")
        active = dashboard.active_tasks()
        assert len(active) == 1
        assert active[0].agent_id is None
