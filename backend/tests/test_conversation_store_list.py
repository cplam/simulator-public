from src.management._conversation_store import ConversationStore


class _DummyManager:
    pass


def test_list_conversations_filters_and_returns_snapshots():
    store = ConversationStore(_DummyManager())
    store._conversations_by_id = {
        1: {
            "participants": ["Ada", "Bob"],
            "active_participants": ["Ada", "Bob"],
            "started_at": "2026-01-01 09:00:00",
            "ended_at": None,
            "messages": [{"sender": "Ada", "timestamp": "2026-01-01 09:01:00", "message": "Hi"}],
        },
        2: {
            "participants": ["Ada", "Calvin"],
            "active_participants": ["Ada"],
            "started_at": "2026-01-01 10:00:00",
            "ended_at": "2026-01-01 10:15:00",
            "ended_reason": "timeout",
            "messages": [],
        },
    }

    result = store.list_conversations(["Ada", "Bob"])

    assert len(result) == 1
    assert result[0]["id"] == 1
    assert result[0]["message_count"] == 1
    assert result[0]["last_message_at"] == "2026-01-01 09:01:00"

    # Returned payload must not expose internal mutable references.
    result[0]["participants"].append("Hacker")
    assert store._conversations_by_id[1]["participants"] == ["Ada", "Bob"]
