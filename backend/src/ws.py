from flask_sock import Sock
import json
import threading
from typing import Set, Any, Dict

sock = Sock()

# Connected conversation WebSocket clients
_conversation_clients: Set = set()
_conversation_clients_lock = threading.Lock()


def init_app(app):
    """Initialize Sock with the given Flask app."""
    sock.init_app(app)
    
    @sock.route('/api/conversations/ws')
    def conversations_ws(ws):
        """WebSocket endpoint for real-time conversation updates."""
        with _conversation_clients_lock:
            _conversation_clients.add(ws)
        try:
            # Send initial connection confirmation
            ws.send(json.dumps({"type": "connected", "message": "Conversation updates enabled"}))
            # Keep connection alive and listen for any client messages (ping/pong)
            while True:
                try:
                    message = ws.receive(timeout=30)
                    if message is None:
                        break
                    # Handle ping messages
                    try:
                        data = json.loads(message)
                        if data.get("type") == "ping":
                            ws.send(json.dumps({"type": "pong"}))
                    except (json.JSONDecodeError, TypeError):
                        pass
                except Exception:
                    break
        finally:
            with _conversation_clients_lock:
                _conversation_clients.discard(ws)


def broadcast_conversation_event(event_type: str, data: Dict[str, Any]) -> None:
    """Broadcast a conversation event to all connected WebSocket clients.

    Args:
        event_type: Type of event. Supported values:
            - 'new_message'         — a new message was added to a conversation
            - 'conversation_ended'  — a conversation finished
            - 'relationship_updated'— relationship scores changed after a conversation
            - 'snapshot_loaded'     — snapshot restore completed; clients should refetch conversations
        data: Event payload data
    """
    message = json.dumps({"type": event_type, "data": data})
    
    with _conversation_clients_lock:
        clients = list(_conversation_clients)
    
    dead_clients = []
    for client in clients:
        try:
            client.send(message)
        except Exception:
            dead_clients.append(client)
    
    # Clean up dead connections
    if dead_clients:
        with _conversation_clients_lock:
            for client in dead_clients:
                _conversation_clients.discard(client)


__all__ = ["sock", "init_app", "broadcast_conversation_event"]
