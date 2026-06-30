"""Backward-compatibility shim.

The ``AgentManager`` class has been refactored into the ``management``
sub-package.  All existing imports of the form
``from .AgentManager import AgentManager`` continue to work.
"""
from .management import AgentManager  # noqa: F401

__all__ = ["AgentManager"]
