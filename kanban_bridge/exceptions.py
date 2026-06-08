"""Custom exceptions for the Kanban Bridge."""


class KanbanBridgeError(Exception):
    """Base exception for all Kanban Bridge errors."""


class NoAgentAvailableError(KanbanBridgeError):
    """Raised when no agent can be found for a task."""


class TaskTransitionError(KanbanBridgeError):
    """Raised when an invalid Kanban state transition is attempted."""


class AgentSpawnError(KanbanBridgeError):
    """Raised when spawning an agent fails."""


class HeartbeatTimeoutError(KanbanBridgeError):
    """Raised when an agent heartbeat times out."""


class DeliveryFailedError(KanbanBridgeError):
    """Raised when a gateway delivery fails."""
