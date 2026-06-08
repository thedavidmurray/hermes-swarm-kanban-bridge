"""Agent selection dispatcher using the cost-aware dispatch router."""

import yaml
from pathlib import Path
from typing import List, Optional

from dispatch.router import route, RouterConfig
from kanban_bridge.exceptions import NoAgentAvailableError


# Synthetic mapping for known Fireworks models used in swarm profiles.
_MODEL_COSTS = {
    "kimi-k2p6-turbo": 0.5,
    "claude-sonnet-4-20250514": 3.0,
}

_MODEL_PERFORMANCE = {
    "kimi-k2p6-turbo": 0.88,
    "claude-sonnet-4-20250514": 0.92,
}


class ProfileRegistry:
    """Loads swarm-profile YAML configs and converts them into agent dicts
    compatible with ``dispatch.router.route``.
    """

    def __init__(self, profiles_dir: str = "/tmp/opportunity-1-swarm-profiles/profiles"):
        self.profiles_dir = Path(profiles_dir)

    def load_agents(self) -> List[dict]:
        """Read every profile directory and return a list of agent dicts."""
        agents: List[dict] = []
        if not self.profiles_dir.exists():
            return agents
        for profile_dir in self.profiles_dir.iterdir():
            if not profile_dir.is_dir():
                continue
            config_path = profile_dir / "config.yaml"
            if not config_path.exists():
                continue
            try:
                with open(config_path, "r") as f:
                    data = yaml.safe_load(f)
            except Exception:
                continue
            model = data.get("model", {})
            default_model = model.get("default", "")
            model_name = default_model.split("/")[-1] if default_model else ""
            cost = _MODEL_COSTS.get(model_name, 1.0)
            performance = _MODEL_PERFORMANCE.get(model_name, 0.5)
            toolsets = data.get("toolsets", [])
            categories = list(set(str(t).lower() for t in toolsets))
            if not categories:
                categories = ["routine"]
            agents.append(
                {
                    "id": profile_dir.name,
                    "performance": {
                        "routine": performance,
                        "code": performance,
                        "research": performance,
                        "architecture": performance,
                        "alert": performance,
                        "status": performance,
                    },
                    "cost": {"dollars_per_1m_tokens": cost},
                    "categories": categories,
                }
            )
        return agents


class AgentDispatcher:
    """Routes tasks to the cheapest capable agent using the dispatch router."""

    def __init__(
        self,
        agents: Optional[List[dict]] = None,
        cost_aware: bool = True,
        config: Optional[RouterConfig] = None,
        registry: Optional[ProfileRegistry] = None,
    ):
        self._agents = agents or []
        self.cost_aware = cost_aware
        self.config = config or RouterConfig(cost_aware=cost_aware)
        self.registry = registry

    def _get_agents(self) -> List[dict]:
        if self.registry is not None:
            return self.registry.load_agents()
        return self._agents

    async def dispatch(self, task: dict, exclude: Optional[List[str]] = None) -> str:
        """Select the best agent for *task*, optionally excluding some IDs."""
        agents = self._get_agents()
        if exclude:
            agents = [a for a in agents if a["id"] not in exclude]
        if not agents:
            raise NoAgentAvailableError("No agents available for routing")
        result = route(task, agents, cost_aware=self.cost_aware, config=self.config)
        return result["agent_id"]

    async def dispatch_with_fallback(self, task: dict, exclude: Optional[List[str]] = None) -> str:
        """Dispatch with a blacklist of already-failed agents (fallback routing)."""
        return await self.dispatch(task, exclude=exclude)
