from __future__ import annotations

from backend.src.management._conversation_store import ConversationStore


class _SandboxStub:
    def __init__(self):
        self._tick = 0

    def get_datetime(self) -> str:
        self._tick += 1
        return f"2026-04-04 10:00:{self._tick:02d}"


class _AgentStub:
    def __init__(self, name: str):
        self.name = name
        self._in_conversation = False
        self.events = []

    def is_having_conversation(self) -> bool:
        return self._in_conversation

    def _start_conversation(self, conversation_id: int) -> None:
        self._in_conversation = True

    def create_memory_from_event(self, _event: str) -> None:
        return None

    def queue_event(self, event_data: dict) -> None:
        self.events.append(event_data)


class _ManagerStub:
    def __init__(self):
        self.sandbox = _SandboxStub()
        self._agents = {
            "Alice": _AgentStub("Alice"),
            "Bob": _AgentStub("Bob"),
        }

    def get_agent_by_name(self, name: str):
        return self._agents.get(name)


def _drain_queue(store: ConversationStore, conversation_id: int, max_steps: int = 10) -> None:
    for _ in range(max_steps):
        conv = store.get_conversation_by_id(conversation_id)
        if not conv or not conv.get("message_queue"):
            return
        store.process_time_tick()


def test_only_one_reply_can_commit_per_conversation_version():
    manager = _ManagerStub()
    store = ConversationStore(manager)

    conversation_id = store.create_conversation_session(["Alice", "Bob"])
    assert isinstance(conversation_id, int)
    _drain_queue(store, conversation_id)

    version = store.get_conversation_version_by_id(conversation_id)
    assert isinstance(version, int)

    accepted = store.submit_message_to_queue(
        conversation_id,
        turn=version,
        message={"sender": "Alice", "content": "first", "recipients": ["Bob"]},
        expected_version=version,
    )
    rejected = store.submit_message_to_queue(
        conversation_id,
        turn=version,
        message={"sender": "Bob", "content": "second", "recipients": ["Alice"]},
        expected_version=version,
    )

    assert accepted["accepted"] is True
    assert rejected["accepted"] is False
    assert rejected["reason"] == "stale_version"


def test_stale_agent_can_reconsider_after_version_advances():
    manager = _ManagerStub()
    store = ConversationStore(manager)

    conversation_id = store.create_conversation_session(["Alice", "Bob"])
    assert isinstance(conversation_id, int)
    _drain_queue(store, conversation_id)

    base_version = store.get_conversation_version_by_id(conversation_id)
    assert isinstance(base_version, int)

    first = store.submit_message_to_queue(
        conversation_id,
        turn=base_version,
        message={"sender": "Alice", "content": "first", "recipients": ["Bob"]},
        expected_version=base_version,
    )
    assert first["accepted"] is True

    store.process_time_tick()

    new_version = store.get_conversation_version_by_id(conversation_id)
    assert isinstance(new_version, int)
    assert new_version > base_version

    reconsidered = store.submit_message_to_queue(
        conversation_id,
        turn=new_version,
        message={"sender": "Bob", "content": "updated", "recipients": ["Alice"]},
        expected_version=new_version,
    )
    assert reconsidered["accepted"] is True


def test_processing_one_message_does_not_drop_remaining_queue():
    manager = _ManagerStub()
    store = ConversationStore(manager)

    conversation_id = store.create_conversation_session(["Alice", "Bob"])
    assert isinstance(conversation_id, int)
    _drain_queue(store, conversation_id)

    store.submit_message_to_queue(
        conversation_id,
        turn=999,
        message={"sender": "Alice", "content": "m1", "recipients": ["Bob"]},
    )
    store.submit_message_to_queue(
        conversation_id,
        turn=999,
        message={"sender": "Alice", "content": "m2", "recipients": ["Bob"]},
    )

    conv = store.get_conversation_by_id(conversation_id)
    assert conv is not None
    assert len(conv.get("message_queue", [])) == 2

    store.process_time_tick()

    conv_after = store.get_conversation_by_id(conversation_id)
    assert conv_after is not None
    assert len(conv_after.get("message_queue", [])) == 1
