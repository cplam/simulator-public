"""management – composition-based AgentManager refactor.

Public surface:

    from .management import AgentManager
"""
from ._manager import AgentManager
from ._conversation_store import ConversationStore
from ._notification_service import NotificationService
from ._relationship_updater import RelationshipUpdater
from ._simulation_engine import SimulationEngine

__all__ = [
    "AgentManager",
    "ConversationStore",
    "NotificationService",
    "RelationshipUpdater",
    "SimulationEngine",
]
