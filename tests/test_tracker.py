"""Tests for task tracking: heartbeat, stdout/stderr, completion."""
import pytest
import asyncio
from datetime import datetime, timedelta

from kanban_bridge.tracker import TaskTracker, AgentRun, AgentOutput
from kanban_bridge.exceptions import HeartbeatTimeoutError


class TestAgentRun:
    def test_run_defaults(self):
        run = AgentRun(task_id="t1", agent_id="a1")
        assert run.status == "running"
        assert run.heartbeat_at is None
        assert run.completed_at is None
        assert run.output.return_code is None


class TestTaskTracker:
    @pytest.fixture
    def tracker(self):
        return TaskTracker(heartbeat_timeout=0.1)

    def test_start_task(self, tracker):
        tracker.start_task("t1", "a1")
        run = tracker.get_run("t1")
        assert run is not None
        assert run.agent_id == "a1"
        assert run.status == "running"

    def test_record_heartbeat(self, tracker):
        tracker.start_task("t1", "a1")
        tracker.record_heartbeat("t1")
        run = tracker.get_run("t1")
        assert run.heartbeat_at is not None

    def test_is_alive_with_heartbeat(self, tracker):
        tracker.start_task("t1", "a1")
        tracker.record_heartbeat("t1")
        assert tracker.is_alive("t1") is True

    @pytest.mark.asyncio
    async def test_is_alive_after_timeout(self, tracker):
        tracker.start_task("t1", "a1")
        tracker.record_heartbeat("t1")
        await asyncio.sleep(0.15)
        assert tracker.is_alive("t1") is False

    def test_is_alive_no_heartbeat_yet(self, tracker):
        tracker.start_task("t1", "a1")
        # Without heartbeat, still alive if within timeout of start
        assert tracker.is_alive("t1") is True

    def test_is_alive_no_task(self, tracker):
        assert tracker.is_alive("nonexistent") is False

    def test_record_output(self, tracker):
        tracker.start_task("t1", "a1")
        tracker.record_output("t1", stdout="hello", stderr="error")
        run = tracker.get_run("t1")
        assert run.output.stdout == ["hello"]
        assert run.output.stderr == ["error"]

    def test_mark_completed(self, tracker):
        tracker.start_task("t1", "a1")
        tracker.mark_completed("t1", return_code=0)
        run = tracker.get_run("t1")
        assert run.status == "completed"
        assert run.completed_at is not None
        assert run.output.return_code == 0

    def test_mark_failed(self, tracker):
        tracker.start_task("t1", "a1")
        tracker.mark_completed("t1", return_code=1)
        run = tracker.get_run("t1")
        assert run.status == "failed"
        assert run.output.return_code == 1

    def test_mark_completed_nonexistent(self, tracker):
        # Should not raise
        tracker.mark_completed("t1", return_code=0)
        assert tracker.get_run("t1") is None

    def test_all_runs(self, tracker):
        tracker.start_task("t1", "a1")
        tracker.start_task("t2", "a2")
        runs = tracker.all_runs()
        assert len(runs) == 2
        assert {r.task_id for r in runs} == {"t1", "t2"}

    @pytest.mark.asyncio
    async def test_heartbeat_monitor_raises_on_timeout(self, tracker):
        tracker.start_task("t1", "a1")
        # Wait longer than timeout
        await asyncio.sleep(0.15)
        with pytest.raises(HeartbeatTimeoutError):
            await tracker.check_heartbeat("t1")

    @pytest.mark.asyncio
    async def test_heartbeat_monitor_ok(self, tracker):
        tracker.start_task("t1", "a1")
        tracker.record_heartbeat("t1")
        # Should not raise
        await tracker.check_heartbeat("t1")
