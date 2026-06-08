"""Tests for the agent dispatcher with cost-aware routing."""
import pytest

from kanban_bridge.dispatcher import AgentDispatcher, ProfileRegistry
from kanban_bridge.exceptions import NoAgentAvailableError
from dispatch.router import RouterConfig


class TestAgentDispatcher:
    @pytest.fixture
    def agents(self):
        return [
            {
                "id": "cheap",
                "performance": {"routine": 0.9, "code": 0.9},
                "cost": {"dollars_per_1m_tokens": 0.5},
                "categories": ["routine", "code"],
            },
            {
                "id": "expensive",
                "performance": {"routine": 0.95, "code": 0.95},
                "cost": {"dollars_per_1m_tokens": 5.0},
                "categories": ["routine", "code"],
            },
        ]

    @pytest.mark.asyncio
    async def test_select_cheapest_capable_agent(self, agents):
        dispatcher = AgentDispatcher(agents=agents, cost_aware=True)
        task = {"category": "routine", "title": "Daily update"}
        agent_id = await dispatcher.dispatch(task)
        assert agent_id == "cheap"

    @pytest.mark.asyncio
    async def test_fallback_excludes_failed_agent(self, agents):
        dispatcher = AgentDispatcher(agents=agents, cost_aware=True)
        task = {"category": "routine", "title": "Daily update"}
        agent_id = await dispatcher.dispatch_with_fallback(task, exclude=["cheap"])
        assert agent_id == "expensive"

    @pytest.mark.asyncio
    async def test_no_agent_available_raises(self, agents):
        dispatcher = AgentDispatcher(agents=agents, cost_aware=True)
        task = {"category": "routine", "title": "Daily update"}
        with pytest.raises(NoAgentAvailableError):
            await dispatcher.dispatch_with_fallback(task, exclude=["cheap", "expensive"])

    @pytest.mark.asyncio
    async def test_empty_agents_raises(self):
        dispatcher = AgentDispatcher(agents=[], cost_aware=True)
        task = {"category": "routine"}
        with pytest.raises(NoAgentAvailableError):
            await dispatcher.dispatch(task)

    @pytest.mark.asyncio
    async def test_non_cost_aware_routing(self, agents):
        # Equalise cost so that performance becomes the deciding factor.
        agents[0]["cost"]["dollars_per_1m_tokens"] = 1.0
        agents[1]["cost"]["dollars_per_1m_tokens"] = 1.0
        dispatcher = AgentDispatcher(agents=agents, cost_aware=False)
        task = {"category": "routine", "title": "Daily update"}
        agent_id = await dispatcher.dispatch(task)
        # expensive has higher performance, so it should win when cost is equal
        assert agent_id == "expensive"

    @pytest.mark.asyncio
    async def test_custom_router_config(self, agents):
        config = RouterConfig(cost_aware=True, weights={"performance": 0.1, "affinity": 0.1, "cost": 0.8})
        dispatcher = AgentDispatcher(agents=agents, cost_aware=True, config=config)
        task = {"category": "routine", "title": "Daily update"}
        agent_id = await dispatcher.dispatch(task)
        assert agent_id == "cheap"

    @pytest.mark.asyncio
    async def test_profile_registry_load(self):
        registry = ProfileRegistry()
        agents = registry.load_agents()
        assert len(agents) >= 1
        for agent in agents:
            assert "id" in agent
            assert "performance" in agent
            assert "cost" in agent
            assert "categories" in agent

    @pytest.mark.asyncio
    async def test_dispatch_uses_registry(self):
        registry = ProfileRegistry()
        dispatcher = AgentDispatcher(registry=registry, cost_aware=True)
        task = {"category": "routine", "title": "Daily update"}
        agent_id = await dispatcher.dispatch(task)
        assert agent_id in {a["id"] for a in registry.load_agents()}
