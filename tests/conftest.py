"""Pytest configuration and shared fixtures."""
import sys
from pathlib import Path

# Add sibling workstreams to Python path so dispatch / gateway_multiplex are importable.
sys.path.insert(0, str(Path("/tmp/opportunity-3-cost-optimizer")))
sys.path.insert(0, str(Path("/tmp/opportunity-5-gateway-multiplex")))

# Ensure the project root is on the path so ``import kanban_bridge`` works.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_PROJECT_ROOT))

import pytest
from unittest.mock import AsyncMock, MagicMock

from gateway_multiplex.config import RoutingConfig
from gateway_multiplex.multiplexer import GatewayMultiplexer


@pytest.fixture
def sample_agents():
    """Return a list of synthetic agent dicts compatible with dispatch.router."""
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
        {
            "id": "scribe",
            "performance": {"routine": 0.85, "code": 0.85, "status": 0.85},
            "cost": {"dollars_per_1m_tokens": 0.5},
            "categories": ["terminal", "file", "web"],
        },
    ]


@pytest.fixture
def gateway_multiplexer():
    """Return a mocked GatewayMultiplexer that always succeeds."""
    config = RoutingConfig.load_from_dict({
        "agents": {
            "hive": {"channels": ["discord"], "work_types": ["status"]},
            "kilo": {"channels": ["telegram"], "work_types": ["status"]},
            "scribe": {"channels": ["discord"], "work_types": ["status"]},
        },
        "channels": {
            "discord": {"type": "discord", "fallback": None},
            "telegram": {"type": "telegram", "fallback": None},
        },
    })
    channels = {
        "discord": MagicMock(),
        "telegram": MagicMock(),
    }
    for ch in channels.values():
        ch.send = AsyncMock(return_value=True)
    return GatewayMultiplexer(config, channels)
