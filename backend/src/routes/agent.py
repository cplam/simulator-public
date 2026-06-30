from flask import Blueprint, jsonify, current_app, request, make_response
from datetime import datetime, timezone
from typing import Any, Callable, Dict
import json
import hashlib
from src.Utils import TimeUtils
from src.ws import sock
from src.SimulationLogger import get_logger

agent_bp = Blueprint('agent', __name__, url_prefix='/api/agent')


def _utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')


def _json_safe(value: Any):
    """Recursively convert numpy types and other non-serializable objects."""
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_safe(v) for v in value]
    # numpy arrays / scalars expose tolist/item
    to_list = getattr(value, 'tolist', None)
    if callable(to_list):
        try:
            return _json_safe(to_list())
        except Exception:
            pass
    item = getattr(value, 'item', None)
    if callable(item):
        try:
            return item()
        except Exception:
            pass
    return value


def _parse_participants(raw: str, sandbox) -> list[str]:
    names: list[str] = []
    for token in (raw or '').split(','):
        cleaned = token.strip()
        if not cleaned:
            continue
        if cleaned.isdigit():
            ag = sandbox.get_agent(int(cleaned))
            if ag:
                names.append(ag.name)
                continue
        names.append(cleaned)
    return names

@agent_bp.get('/')
def list_agents():
    sandbox = current_app.config['SANDBOX']
    data = sandbox.list_agents_summary()
    return jsonify({
        "data": data,
        "timestamp": _utc_timestamp(),
        "http_status": 200
    }), 200


@agent_bp.get('/render-state')
def list_agents_render_state():
    """Return batched agent render data including current positions."""
    sandbox = current_app.config['SANDBOX']
    summaries = sandbox.list_agents_summary() or []
    objects = getattr(sandbox, 'agent_objects', []) or []
    by_id = {
        getattr(agent, 'user_id', None): agent
        for agent in objects
        if getattr(agent, 'user_id', None) is not None
    }

    payload = []
    for item in summaries:
        user_id = item.get('user_id')
        agent = by_id.get(user_id)
        payload.append({
            "user_id": user_id,
            "name": item.get('name'),
            "age": item.get('age'),
            "action_state": item.get('action_state'),
            "action_icon": item.get('action_icon'),
            "current_position": _json_safe(getattr(agent, 'current_position', None)),
        })

    return jsonify({
        "data": payload,
        "timestamp": _utc_timestamp(),
        "http_status": 200,
    }), 200


@agent_bp.get('/manager/time-feed')
def agent_manager_time_feed():
    sandbox = current_app.config['SANDBOX']
    manager = current_app.config.get('AGENT_MANAGER')
    if manager is None:
        return jsonify({
            "data": {"error": "Agent manager unavailable"},
            "timestamp": _utc_timestamp(),
            "http_status": 503
        }), 503

    try:
        manager.drain_time_notifications()
    except Exception:
        pass

    notifications = manager.get_recent_notifications()
    payload = {
        "time_unit_minutes": sandbox.get_time_unit_minutes(),
        "count": len(notifications),
        "notifications": notifications,
    }
    return jsonify({
        "data": payload,
        "timestamp": _utc_timestamp(),
        "http_status": 200
    }), 200


@agent_bp.get('/conversations')
def agent_conversations():
    sandbox = current_app.config['SANDBOX']
    manager = current_app.config.get('AGENT_MANAGER') or getattr(sandbox, 'agent_manager', None)
    if manager is None:
        return jsonify({
            "data": {"error": "Agent manager unavailable"},
            "timestamp": _utc_timestamp(),
            "http_status": 503
        }), 503

    participants_raw = (request.args.get('participants') or '').strip()
    participants = None
    if participants_raw:
        participants = _parse_participants(participants_raw, sandbox)
        if len(participants) != 2:
            return jsonify({
                "data": {"error": "Provide exactly two participants (names or ids)"},
                "timestamp": _utc_timestamp(),
                "http_status": 400
            }), 400

    conv_id_raw = request.args.get('conversation_id')
    conv_id_filter = None
    if conv_id_raw:
        try:
            conv_id_filter = int(conv_id_raw)
        except Exception:
            return jsonify({
                "data": {"error": "conversation_id must be an integer"},
                "timestamp": _utc_timestamp(),
                "http_status": 400
            }), 400

    include_messages = (request.args.get('include_messages') or 'true').lower() != 'false'

    conversations = manager.list_conversations(participants)
    if conv_id_filter is not None:
        conversations = [c for c in conversations if c.get('id') == conv_id_filter]

    conversations.sort(key=lambda c: c.get('id', 0))
    payload_convs = []
    for conv in conversations:
        all_participants = conv.get('participants', [])
        # active_participants: who is currently in the conversation.
        # Falls back to all participants when not explicitly tracked (e.g. ended convs).
        active_participants = conv.get('active_participants')
        item = {
            "id": conv.get('id'),
            "participants": all_participants,
            "active_participants": active_participants if active_participants is not None else all_participants,
            "started_at": conv.get('started_at'),
            "ended_at": conv.get('ended_at'),
            "last_message_at": conv.get('last_message_at'),
            "message_count": conv.get('message_count', len(conv.get('messages', []) or [])),
        }
        if 'ended_reason' in conv:
            item['ended_reason'] = conv.get('ended_reason')
        if conv.get('turn_decisions'):
            item['turn_decisions'] = conv.get('turn_decisions')
        if include_messages:
            item['messages'] = _json_safe(conv.get('messages', []))
        payload_convs.append(item)

    return jsonify({
        "data": {
            "count": len(payload_convs),
            "conversations": payload_convs
        },
        "timestamp": _utc_timestamp(),
        "http_status": 200
    }), 200


@sock.route('/api/agent/manager/time/ws')
def agent_manager_time_ws(ws):
    manager = current_app.config.get('AGENT_MANAGER')
    sandbox = current_app.config.get('SANDBOX')
    if manager is None or sandbox is None:
        try:
            ws.send(json.dumps({
                "type": "error",
                "message": "Agent manager unavailable"
            }))
        except Exception:
            pass
        return

    listener = manager.register_notification_listener()
    try:
        try:
            manager.drain_time_notifications()
        except Exception:
            pass

        snapshot = {
            "type": "snapshot",
            "time_unit_minutes": sandbox.get_time_unit_minutes(),
            "notifications": manager.get_recent_notifications(),
        }
        try:
            ws.send(json.dumps(snapshot))
        except Exception:
            return

        while True:
            try:
                item = listener.get()
            except Exception:
                break
            if item is None:
                break
            message = {
                "type": "update",
                "time_unit_minutes": sandbox.get_time_unit_minutes(),
                "notification": item,
            }
            try:
                ws.send(json.dumps(message))
            except Exception:
                break
    finally:
        manager.unregister_notification_listener(listener)

@agent_bp.get('/<int:user_id>')
def agent_profile(user_id: int):
    """Return full agent profile OR subset of fields if 'fields' query param supplied.

    /api/agent/1 -> full profile
    /api/agent/1?fields=age,goals -> only requested fields (unknown fields ignored, reported under missing_fields)
    """
    sandbox = current_app.config['SANDBOX']
    ag = sandbox.get_agent(user_id)
    if not ag:
        return jsonify({
            "data": {"error": f"Agent {user_id} not found"},
            "timestamp": _utc_timestamp(),
            "http_status": 404
        }), 404

    full = ag.get_profile()
    full['time'] = sandbox.get_human_time()  # override with human-readable time
    raw_fields = request.args.get('fields')
    if not raw_fields:
        return jsonify({
            "data": full,
            "timestamp": _utc_timestamp(),
            "http_status": 200
        }), 200

    requested = [f.strip() for f in raw_fields.split(',') if f.strip()]
    subset = {}
    missing = []
    for f in requested:
        if f in full:
            subset[f] = full[f]
        else:
            # allow also the whitelisted field accessors names
            acc = _FIELD_ACCESSORS.get(f)
            if acc:
                try:
                    subset[f] = acc(ag)
                except Exception:
                    missing.append(f)
            else:
                missing.append(f)
    payload = {"user_id": user_id, "fields": subset}
    if missing:
        payload["missing_fields"] = missing
    return jsonify({
        "data": payload,
        "timestamp": _utc_timestamp(),
        "http_status": 200
    }), 200

@agent_bp.get('/<int:user_id>/test_todo')
def test_todo(user_id: int):
    sandbox = current_app.config['SANDBOX']
    ag = sandbox.get_agent(user_id)
    if not ag:
        return jsonify({
            "data": {"error": f"Agent {user_id} not found"},
            "timestamp": _utc_timestamp(),
            "http_status": 404
        }), 404

    # Call the planning method and return the result
    result = ag.plan_todo_list(return_prompt=True)
    return jsonify({
        "data": {"user_id": user_id, "todo_list": result[0], "system_prompt": result[1]['system'], "user_prompt": result[1]['user']},
        "timestamp": _utc_timestamp(),
        "http_status": 200
    }), 200

@agent_bp.post('/<int:user_id>/decide_activity')
def decide_activity(user_id: int):
    """Agent decides what activity to do next based on profile, goals, and todo list."""
    sandbox = current_app.config['SANDBOX']
    ag = sandbox.get_agent(user_id)
    if not ag:
        return jsonify({
            "data": {"error": f"Agent {user_id} not found"},
            "timestamp": _utc_timestamp(),
            "http_status": 404
        }), 404

    result = ag.decide_activity()
    return jsonify({
        "data": {"user_id": user_id, "response": result},
        "timestamp": _utc_timestamp(),
        "http_status": 200
    }), 200

@agent_bp.get('/<int:user_id>/test_invoke')
def test_invoke(user_id: int):
    sandbox = current_app.config['SANDBOX']
    ag = sandbox.get_agent(user_id)
    if not ag:
        return jsonify({
            "data": {"error": f"Agent {user_id} not found"},
            "timestamp": _utc_timestamp(),
            "http_status": 404
        }), 404

    # Call the planning method and return the result
    result = ag.invoke("Chat with Bob to come up with a rough plan about the upcoming school event.")
    return jsonify({
        "data": {"user_id": user_id, "response": result},
        "timestamp": _utc_timestamp(),
        "http_status": 200
    }), 200

@agent_bp.post('/<int:user_id>/invoke')
def agent_invoke(user_id: int):
    sandbox = current_app.config['SANDBOX']
    ag = sandbox.get_agent(user_id)
    if not ag:
        return jsonify({
            "data": {"error": f"Agent {user_id} not found"},
            "timestamp": _utc_timestamp(),
            "http_status": 404
        }), 404
    
    payload = request.get_json(silent=True) or {}
    # Accept either "message" or "prompt" fields
    message = payload.get('message') or payload.get('prompt') or payload.get('user_prompt')
    if not message or not isinstance(message, str):
        return jsonify({
            "data": {"error": "Missing required JSON field 'message' (string)"},
            "timestamp": _utc_timestamp(),
            "http_status": 400
        }), 400

    # Call the planning method and return the result
    result = ag.invoke(str(message))
    return jsonify({
        "data": {"user_id": user_id, "response": result},
        "timestamp": _utc_timestamp(),
        "http_status": 200
    }), 200

@agent_bp.post('/<int:user_id>/interview-mock')
def agent_interview_mock(user_id: int):
    """Mock interview endpoint for testing (returns hardcoded response without LLM call)."""
    sandbox = current_app.config['SANDBOX']
    ag = sandbox.get_agent(user_id)
    if not ag:
        return jsonify({
            "data": {"error": f"Agent {user_id} not found"},
            "timestamp": _utc_timestamp(),
            "http_status": 404
        }), 404
    
    payload = request.get_json(silent=True) or {}
    message = payload.get('message')
    if not message or not isinstance(message, str):
        return jsonify({
            "data": {"error": "Missing required JSON field 'message' (string)"},
            "timestamp": _utc_timestamp(),
            "http_status": 400
        }), 400

    # Return a simple mock response
    responses = {
        1: f"Hello! Thanks for asking, {ag.name} here. That's a great question about my day.",
        2: f"Hi there! I appreciate you checking in. I'm {ag.name}, and I've been thinking about...",
        3: f"Oh, nice to hear from you! I'm doing well, thanks for asking. As {ag.name}, I...",
        4: f"Hello! It's nice to meet you. I'm {ag.name}, and I'm quite happy these days.",
        5: f"Hey! Thanks for the greeting. I'm {ag.name}, and I'm looking forward to...",
    }
    response_text = responses.get(user_id, f"Hi! I'm {ag.name}. I appreciate you reaching out!")
    
    get_logger().debug(f"[Interview Mock API] Processing message for agent {user_id} ({ag.name}): {message[:100]}")
    return jsonify({
        "data": {"user_id": user_id, "message": message, "response": response_text},
        "timestamp": _utc_timestamp(),
        "http_status": 200
    }), 200

@agent_bp.post('/<int:user_id>/interview')
def agent_interview(user_id: int):
    """Handle interview/chat with an agent."""
    sandbox = current_app.config['SANDBOX']
    ag = sandbox.get_agent(user_id)
    if not ag:
        error_msg = f"Agent {user_id} not found"
        get_logger().warning(f"[Interview API] {error_msg}")
        return jsonify({
            "data": {"error": error_msg},
            "timestamp": _utc_timestamp(),
            "http_status": 404
        }), 404
    
    payload = request.get_json(silent=True) or {}
    message = payload.get('message')
    if not message or not isinstance(message, str):
        error_msg = "Missing required JSON field 'message' (string)"
        get_logger().warning(f"[Interview API] {error_msg}, received: {payload}")
        return jsonify({
            "data": {"error": error_msg},
            "timestamp": _utc_timestamp(),
            "http_status": 400
        }), 400

    try:
        get_logger().info(f"[Interview API] Processing message for agent {user_id} ({ag.name}): {message[:100]}")
        # Call the interview method
        response = ag.interview(str(message))
        get_logger().debug(f"[Interview API] Got response from agent {user_id}: {str(response)[:100]}")
        # Ensure response is JSON-safe (convert numpy types)
        response_safe = _json_safe(response)
        return jsonify({
            "data": {"user_id": user_id, "message": message, "response": response_safe},
            "timestamp": _utc_timestamp(),
            "http_status": 200
        }), 200
    except Exception as e:
        error_msg = f"Interview failed: {str(e)}"
        get_logger().error(f"[Interview API] ERROR for agent {user_id}: {error_msg}")
        import traceback
        traceback.print_exc()
        return jsonify({
            "data": {"error": error_msg},
            "timestamp": _utc_timestamp(),
            "http_status": 500
        }), 500

# Whitelisted single-field accessors
_FIELD_ACCESSORS: Dict[str, Callable[[Any], Any]] = {
    'name': lambda a: a.name,
    'age': lambda a: a.age,
    'personality': lambda a: a.personality,
    'identity': lambda a: a.identity,
    'habits': lambda a: a.habits,
    'hobbies': lambda a: a.hobbies,
    'goals': lambda a: a.goals,
    'todo': lambda a: a.todo,
    'daily_plan': lambda a: getattr(a, 'daily_plan', []),
    'weekly_plan': lambda a: getattr(a, 'weekly_plan', []),
    'display_state': lambda a: a.get_display_state() if hasattr(a, 'get_display_state') else '',
    'activity_state': lambda a: getattr(a, 'activity_state', {}),
    'conversation_state': lambda a: getattr(a, 'conversation_state', {}),
    'movement_state': lambda a: getattr(a, 'movement_state', {}),
    'current_position': lambda a: a.current_position,
    'current_venue': lambda a: getattr(a, 'current_venue', None),
    # Return sanitized memory_stream (strip transient keys) same as get_profile()
    'memory_stream': lambda a: a.get_profile().get('memory_stream'),
    'relationships': lambda a: a.relationships,
}

@agent_bp.get('/relationships/all')
def all_relationships():
        """Return relationships for all agents in a single payload to reduce N+1 requests.

        Response format:
            {
                "data": {
                    "count": <num_agents>,
                    "agents": [
                        {"user_id":1, "name":"Alice", "relationships": { ... } },
                        ...
                    ]
                }
            }
        """
        sandbox = current_app.config.get('SANDBOX')
        agents_list = []
        for ag in getattr(sandbox, 'agent_objects', []) or []:
                try:
                        agents_list.append({
                                'user_id': ag.user_id,
                                'name': ag.name,
                                'relationships': getattr(ag, 'relationships', {}) or {}
                        })
                except Exception:
                        continue
        return jsonify({
                'data': {
                        'count': len(agents_list),
                        'agents': agents_list
                },
        'timestamp': _utc_timestamp(),
                'http_status': 200
        }), 200

@agent_bp.get('/<int:user_id>/<string:field>')
def agent_field(user_id: int, field: str):
    sandbox = current_app.config['SANDBOX']
    ag = sandbox.get_agent(user_id)
    if not ag:
        return jsonify({
            "data": {"error": f"Agent {user_id} not found"},
            "timestamp": _utc_timestamp(),
            "http_status": 404
        }), 404
    accessor = _FIELD_ACCESSORS.get(field)
    if accessor is None:
        return jsonify({
            "data": {"error": f"Unsupported field '{field}'"},
            "timestamp": _utc_timestamp(),
            "http_status": 400
        }), 400
    try:
        value = accessor(ag)
    except Exception as e:
        return jsonify({
            "data": {"error": f"Failed to access field '{field}': {e}"},
            "timestamp": _utc_timestamp(),
            "http_status": 500
        }), 500
    return jsonify({
        "data": {"user_id": user_id, "field": field, "value": value},
        "timestamp": _utc_timestamp(),
        "http_status": 200
    }), 200

@agent_bp.get('/<int:user_id>/memories/short')
def agent_short_memories(user_id: int):
    sandbox = current_app.config['SANDBOX']
    ag = sandbox.get_agent(user_id)
    if not ag:
        return jsonify({
            "data": {"error": f"Agent {user_id} not found"},
            "timestamp": _utc_timestamp(),
            "http_status": 404
        }), 404
    mems = ag.memory_stream.get('short_term_memory', []) if getattr(ag, 'memory_stream', None) else []
    mems_list = list(mems) if isinstance(mems, (list, tuple)) else list(mems or [])
    payload_mems = _json_safe(mems_list)
    return jsonify({
        "data": {"user_id": user_id, "count": len(mems_list), "short_term_memory": payload_mems},
        "timestamp": _utc_timestamp(),
        "http_status": 200
    }), 200

@agent_bp.get('/<int:user_id>/memories/long')
def agent_long_memories(user_id: int):
    sandbox = current_app.config['SANDBOX']
    ag = sandbox.get_agent(user_id)
    if not ag:
        return jsonify({
            "data": {"error": f"Agent {user_id} not found"},
            "timestamp": _utc_timestamp(),
            "http_status": 404
        }), 404
    mems = ag.memory_stream.get('long_term_memory', []) if getattr(ag, 'memory_stream', None) else []
    mems_list = list(mems) if isinstance(mems, (list, tuple)) else list(mems or [])
    payload_mems = _json_safe(mems_list)
    return jsonify({
        "data": {"user_id": user_id, "count": len(mems_list), "long_term_memory": payload_mems},
        "timestamp": _utc_timestamp(),
        "http_status": 200
    }), 200

@agent_bp.get('/<int:user_id>/memories')
def agent_memories_paginated(user_id: int):
    """Paginated memory retrieval.

        Query Params:
            type: short|long|all (default all)
            limit: int > 0 or 'all' (default 20, max 500 per page unless 'all')
            offset: int >=0 (default 0)
            sort: timestamp|importance|happiness (default timestamp)
            order: asc|desc (default desc)
            q: substring filter (case-insensitive) on details or involved_agents
            involved: filter to only events whose involved_agents contains the (case-insensitive) name
            fields: comma list subset of {timestamp,details,importance,happiness,involved_agents} (default all)

    Response:
      {
        data: {
          user_id: int,
          type: str,
          total: int,
          limit: int|"all",
          offset: int,
          sort: str,
          order: str,
          items: [ {timestamp, details, importance?, happiness?, involved_agents?} ]
        }
      }
    """
    sandbox = current_app.config['SANDBOX']
    ag = sandbox.get_agent(user_id)
    if not ag:
        return jsonify({
            "data": {"error": f"Agent {user_id} not found"},
               "timestamp": _utc_timestamp(),
            "http_status": 404
        }), 404
    q_type = (request.args.get('type') or 'all').lower()
    if q_type not in ('short','long','all'):
        q_type = 'all'
    q_limit_raw = (request.args.get('limit') or '').lower()
    q_offset = request.args.get('offset') or '0'
    q_sort = (request.args.get('sort') or 'timestamp').lower()
    if q_sort not in ('timestamp','importance','happiness'):
        q_sort = 'timestamp'
    q_order = (request.args.get('order') or 'desc').lower()
    if q_order not in ('asc','desc'):
        q_order = 'desc'
    q_sub = (request.args.get('q') or '').strip().lower()
    q_involved = (request.args.get('involved') or '').strip().lower()
    raw_fields = (request.args.get('fields') or '').strip()
    requested_fields = None
    if raw_fields:
        requested_fields = [f.strip() for f in raw_fields.split(',') if f.strip()]
        allowed = { 'timestamp','details','importance','happiness','involved_agents' }
        requested_fields = [f for f in requested_fields if f in allowed]
        if not requested_fields:
            requested_fields = None  # fallback to all
    # Build base lists
    ms = getattr(ag, 'memory_stream', {}) or {}
    stm = ms.get('short_term_memory', []) if isinstance(ms, dict) else []
    ltm = ms.get('long_term_memory', []) if isinstance(ms, dict) else []
    if not isinstance(stm, list):
        stm = []
    if not isinstance(ltm, list):
        ltm = []
    if q_type == 'short':
        events = list(stm)
    elif q_type == 'long':
        events = list(ltm)
    else:
        events = list(stm) + list(ltm)
    # Sanitize + shallow copy removing _embedding
    sanitized = []
    for ev in events:
        if isinstance(ev, dict):
            clean = {k:v for k,v in ev.items() if k != '_embedding'}
            sanitized.append(clean)
    # Filter by substring if q_sub provided
    if q_sub:
        def _hit_q(ev):
            details = str(ev.get('details','')).lower()
            if q_sub in details:
                return True
            inv = ev.get('involved_agents', [])
            if isinstance(inv, list):
                for a in inv:
                    if q_sub in str(a).lower():
                        return True
            return False
        sanitized = [ev for ev in sanitized if _hit_q(ev)]
    # Capture list after substring filtering (used for distinct involved list BEFORE the 'involved' narrowing)
    sanitized_pre_involved = list(sanitized)
    # Filter by involved agent name if provided (narrow results) BUT we will keep the distinct list from pre-filter
    if q_involved:
        def _hit_involved(ev):
            inv = ev.get('involved_agents', [])
            if not isinstance(inv, list):
                return False
            for a in inv:
                if q_involved == str(a).lower():
                    return True
            return False
        sanitized = [ev for ev in sanitized if _hit_involved(ev)]
    # Sorting
    def _parse_ts(s):
        try:
            dt = datetime.fromisoformat(s.replace('Z','+00:00'))
            # Ensure datetime is offset-aware (use UTC if naive)
            if dt.tzinfo is None:
                from datetime import timezone
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except Exception:
            # Return offset-aware datetime.min for consistent comparison
            from datetime import timezone
            return datetime.min.replace(tzinfo=timezone.utc)
    reverse = (q_order == 'desc')
    if q_sort == 'timestamp':
        sanitized.sort(key=lambda ev: _parse_ts(str(ev.get('timestamp',''))), reverse=reverse)
    elif q_sort == 'importance':
        sanitized.sort(key=lambda ev: float(ev.get('importance',0) or 0), reverse=reverse)
    elif q_sort == 'happiness':
        sanitized.sort(key=lambda ev: float(ev.get('happiness',0) or 0), reverse=reverse)
    total = len(sanitized)
    # Pre-compute page_importance_max across all filtered events (before pagination)
    page_importance_max = 0.0
    if sanitized:
        try:
            page_importance_max = max(float(ev.get('importance',0) or 0) for ev in sanitized)
        except Exception:
            page_importance_max = 0.0
    # Distinct involved agents set (limited) taken from the broader set BEFORE involved filter so dropdown does not collapse
    distinct_involved = []
    seen_names = set()
    for ev in sanitized_pre_involved:
        inv = ev.get('involved_agents', [])
        if isinstance(inv, list):
            for a in inv:
                name_l = str(a).strip()
                key = name_l.lower()
                if key and key not in seen_names:
                    seen_names.add(key)
                    distinct_involved.append(name_l)
                    if len(distinct_involved) >= 300:
                        break
        if len(distinct_involved) >= 300:
            break
    # limit/offset
    if q_limit_raw == 'all':
        limit = 'all'
        page_items = sanitized
        offset = 0
    else:
        try:
            limit_int = int(q_limit_raw) if q_limit_raw else 20
        except Exception:
            limit_int = 20
        limit_int = max(1, min(500, limit_int))
        try:
            offset = int(q_offset)
        except Exception:
            offset = 0
        offset = max(0, offset)
        page_items = sanitized[offset: offset + limit_int]
        limit = limit_int
    # Compute deterministic ETag AFTER pagination inputs are known but BEFORE page slicing applied to signature uniqueness.
    # We include limit/offset + requested_fields so each page / field subset has its own validator and does not 304 incorrectly.
    sig_items = []
    for ev in sanitized:
        ts = str(ev.get('timestamp',''))
        det = str(ev.get('details',''))
        imp = str(ev.get('importance',''))
        hap = str(ev.get('happiness',''))
        sig_items.append(f"{ts}|{det}|{imp}|{hap}")
    fields_sig = 'all' if requested_fields is None else ','.join(requested_fields)
    base_sig = (
        f"uid={user_id};type={q_type};sort={q_sort};order={q_order};q={q_sub};involved={q_involved};"
        f"limit={limit};offset={0 if limit=='all' else offset};fields={fields_sig};count={len(sig_items)};" + "##".join(sig_items)
    )
    etag_hash = hashlib.md5(base_sig.encode('utf-8')).hexdigest()  # nosec: md5 used only as a fast content hash
    etag = f"mem-{etag_hash}"
    inm = request.headers.get('If-None-Match')
    if inm == etag:
        resp = make_response('', 304)
        resp.headers['ETag'] = etag
        resp.headers['Cache-Control'] = 'private, max-age=30'
        return resp

    # Apply fields filtering if requested
    if requested_fields is not None:
        filtered_items = []
        for ev in page_items:
            filtered_items.append({k: ev.get(k) for k in requested_fields})
        page_items = filtered_items

    # Build debug components (truncate long details to avoid huge payload)
    debug_signature_components = {
        "user_id": user_id,
        "type": q_type,
        "sort": q_sort,
        "order": q_order,
        "q": q_sub,
        "involved": q_involved,
        "limit": limit,
        "offset": 0 if limit == 'all' else offset,
        "fields": fields_sig,
        "events_count": len(sig_items),
        "etag": etag,
        "sample_events": [
            {
                "timestamp": ev.get('timestamp'),
                "importance": ev.get('importance'),
                "happiness": ev.get('happiness'),
                "details_preview": (str(ev.get('details',''))[:80] + ('…' if len(str(ev.get('details',''))) > 80 else ''))
            } for ev in sanitized[:5]
        ]
    }
    payload = {
        "data": {
            "user_id": user_id,
            "type": q_type,
            "total": total,
            "limit": limit,
            "offset": 0 if limit == 'all' else offset,
            "sort": q_sort,
            "order": q_order,
            "items": page_items,
            "page_importance_max": page_importance_max,
            "distinct_involved_agents": distinct_involved,
            "applied_fields": requested_fields if requested_fields is not None else 'all',
            "etag_signature_components": debug_signature_components
        },
           "timestamp": _utc_timestamp(),
        "http_status": 200
    }
    resp = make_response(jsonify(payload), 200)
    resp.headers['ETag'] = etag
    resp.headers['Cache-Control'] = 'private, max-age=30'
    return resp

@agent_bp.get('/search')
def agent_search():
    """Search agents by name (substring, case-insensitive) and optional filters.

    Params:
      query: substring to match against name OR identity (optional, if omitted returns all)
      min_age / max_age: integer age filters
      limit: max results (default 20, max 200)
    """
    sandbox = current_app.config['SANDBOX']
    query = (request.args.get('query') or '').strip().lower()
    try:
        min_age = int(request.args.get('min_age')) if request.args.get('min_age') else None
    except Exception:
        min_age = None
    try:
        max_age = int(request.args.get('max_age')) if request.args.get('max_age') else None
    except Exception:
        max_age = None
    try:
        limit = int(request.args.get('limit', '20'))
    except Exception:
        limit = 20
    limit = max(1, min(200, limit))

    results = []
    for ag in getattr(sandbox, 'agent_objects', []) or []:
        if query and query not in ag.name.lower() and query not in getattr(ag, 'identity', '').lower():
            continue
        if min_age is not None and ag.age < min_age:
            continue
        if max_age is not None and ag.age > max_age:
            continue
        
        # Use display_state (shows concurrent states)
        display_state = ag.get_display_state()
        
        if len(results) >= limit:
            break

    return jsonify({
        "data": {"query": query, "count": len(results), "results": results},
        "timestamp": _utc_timestamp(),
        "http_status": 200
    }), 200

@agent_bp.get('/batch')
def agent_batch_fields():
    """Batch fetch selected fields for multiple agents.

    Example:
      /api/agent/batch?ids=1,2,3&fields=name,age,goals

    Returns:
      {
        "data": {
          "count": N,
          "agents": [ {"user_id":1, "fields":{...}}, ... ],
          "missing_agents": [id,...]? (if some not found),
          "invalid_fields": [f,...]? (if none of requested fields valid)
        }
      }
    """
    sandbox = current_app.config.get('SANDBOX')
    raw_ids = (request.args.get('ids') or '').strip()
    raw_fields = (request.args.get('fields') or '').strip()
    if not raw_ids or not raw_fields:
        return jsonify({
            "data": {"error": "Both 'ids' and 'fields' query params are required"},
            "timestamp": _utc_timestamp(),
            "http_status": 400
        }), 400
    try:
        ids = [int(x) for x in raw_ids.split(',') if x.strip()]
    except Exception:
        return jsonify({
            "data": {"error": "Invalid 'ids' parameter"},
            "timestamp": _utc_timestamp(),
            "http_status": 400
        }), 400
    fields = [f.strip() for f in raw_fields.split(',') if f.strip()]
    if not ids or not fields:
        return jsonify({
            "data": {"error": "Empty ids or fields list"},
            "timestamp": _utc_timestamp(),
            "http_status": 400
        }), 400
    # Limit to avoid pathological requests
    if len(ids) > 100:
        ids = ids[:100]
    if len(fields) > 30:
        fields = fields[:30]
    agents_payload = []
    missing_agents = []
    invalid_fields: set[str] = set()
    # Pre-resolve valid field names (those in profile or accessors)
    example_agent = None
    if getattr(sandbox, 'agent_objects', None):
        example_agent = sandbox.agent_objects[0]
    valid_profile_keys = set()
    if example_agent and hasattr(example_agent, 'get_profile'):
        try:
            valid_profile_keys = set(example_agent.get_profile().keys())
        except Exception:
            valid_profile_keys = set()
    for uid in ids:
        ag = sandbox.get_agent(uid)
        if not ag:
            missing_agents.append(uid)
            continue
        subset = {}
        for f in fields:
            if f in valid_profile_keys:
                try:
                    subset[f] = ag.get_profile()[f]
                except Exception:
                    continue
            else:
                acc = _FIELD_ACCESSORS.get(f)
                if acc:
                    try:
                        subset[f] = acc(ag)
                    except Exception:
                        continue
                else:
                    invalid_fields.add(f)
        agents_payload.append({"user_id": uid, "fields": subset})
    payload = {
        "count": len(agents_payload),
        "agents": agents_payload
    }
    if missing_agents:
        payload["missing_agents"] = missing_agents
    if invalid_fields:
        payload["invalid_fields"] = sorted(list(invalid_fields))
    return jsonify({
        "data": payload,
        "timestamp": _utc_timestamp(),
        "http_status": 200
    }), 200
@agent_bp.get('/<int:user_id>/movement/path')
def agent_movement_path(user_id: int):
    """Return current movement path and position info for an agent.
    
    Returns:
        {
            "user_id": int,
            "current_position": [x, y],
            "movement_path": [[x, y], ...],
            "path_index": int,
            "is_moving": bool,
            "target_position": [x, y] or null,
            "progress": float (0.0-1.0)
        }
    """
    sandbox = current_app.config['SANDBOX']
    ag = sandbox.get_agent(user_id)
    if not ag:
        return jsonify({
            "data": {"error": f"Agent {user_id} not found"},
            "timestamp": _utc_timestamp(),
            "http_status": 404
        }), 404
    
    is_moving = 'moving' in ag.get_active_states()
    path_length = len(ag._movement_path)
    progress = 0.0
    if is_moving and path_length > 1:
        progress = ag._movement_path_index / (path_length - 1)
    
    return jsonify({
        "data": {
            "user_id": user_id,
            "current_position": _json_safe(ag.current_position),
            "movement_path": _json_safe(ag._movement_path),
            "path_index": ag._movement_path_index,
            "is_moving": is_moving,
            "target_position": _json_safe(ag._target_position),
            "progress": progress
        },
        "timestamp": _utc_timestamp(),
        "http_status": 200
    }), 200

@agent_bp.get('/<int:user_id>/movement/next-step')
def agent_movement_next_step(user_id: int):
    """Get the next step position in the current movement path.
    
    Returns:
        {
            "user_id": int,
            "current_position": [x, y],
            "next_step": [x, y] or null,
            "steps_remaining": int,
            "is_moving": bool
        }
    """
    sandbox = current_app.config['SANDBOX']
    ag = sandbox.get_agent(user_id)
    if not ag:
        return jsonify({
            "data": {"error": f"Agent {user_id} not found"},
            "timestamp": _utc_timestamp(),
            "http_status": 404
        }), 404
    
    is_moving = 'moving' in ag.get_active_states()
    next_step = None
    steps_remaining = 0
    
    if is_moving and ag._movement_path:
        next_idx = ag._movement_path_index + 1
        if next_idx < len(ag._movement_path):
            next_step = ag._movement_path[next_idx]
            steps_remaining = len(ag._movement_path) - next_idx
    
    return jsonify({
        "data": {
            "user_id": user_id,
            "current_position": _json_safe(ag.current_position),
            "next_step": _json_safe(next_step),
            "steps_remaining": steps_remaining,
            "is_moving": is_moving
        },
        "timestamp": _utc_timestamp(),
        "http_status": 200
    }), 200

@sock.route('/api/agent/<int:user_id>/movement/ws')
def agent_movement_ws(ws, user_id: int):
    """WebSocket endpoint for real-time agent movement updates.
    
    Sends messages with format:
    {
        "type": "snapshot" | "update",
        "user_id": int,
        "current_position": [x, y],
        "movement_path": [[x, y], ...],
        "path_index": int,
        "is_moving": bool,
        "target_position": [x, y] or null,
        "progress": float,
        "moving_speed": int,
        "server_time_ms": int
    }
    """
    sandbox = current_app.config.get('SANDBOX')
    if sandbox is None:
        try:
            ws.send(json.dumps({
                "type": "error",
                "message": "Sandbox unavailable"
            }))
        except Exception:
            pass
        return
    
    ag = sandbox.get_agent(user_id)
    if not ag:
        try:
            ws.send(json.dumps({
                "type": "error",
                "message": f"Agent {user_id} not found"
            }))
        except Exception:
            pass
        return
    
    # Send initial snapshot
    try:
        from src.Agent import MOVING_SPEED
        import time
        path_length = len(ag._movement_path)
        progress = 0.0
        if 'moving' in ag.get_active_states() and path_length > 1:
            progress = ag._movement_path_index / (path_length - 1)
        
        snapshot = {
            "type": "snapshot",
            "user_id": user_id,
            "current_position": _json_safe(ag.current_position),
            "movement_path": _json_safe(ag._movement_path),
            "path_index": ag._movement_path_index,
            "is_moving": 'moving' in ag.get_active_states(),
            "target_position": _json_safe(ag._target_position),
            "progress": progress,
            "moving_speed": MOVING_SPEED,
            "server_time_ms": int(time.time() * 1000)
        }
        ws.send(json.dumps(snapshot))
    except Exception:
        return
    
    # Keep sending updates while moving
    last_position = ag.current_position.copy() if ag.current_position else None
    last_index = ag._movement_path_index
    
    try:
        while True:
            import time
            time.sleep(0.1)  # Update every 100ms
            
            # Check if position or path index changed
            pos_changed = ag.current_position != last_position
            index_changed = ag._movement_path_index != last_index
            
            if pos_changed or index_changed:
                from src.Agent import MOVING_SPEED
                path_length = len(ag._movement_path)
                progress = 0.0
                if 'moving' in ag.get_active_states() and path_length > 1:
                    progress = ag._movement_path_index / (path_length - 1)
                
                update = {
                    "type": "update",
                    "user_id": user_id,
                    "current_position": _json_safe(ag.current_position),
                    "movement_path": _json_safe(ag._movement_path),
                    "path_index": ag._movement_path_index,
                    "is_moving": 'moving' in ag.get_active_states(),
                    "target_position": _json_safe(ag._target_position),
                    "progress": progress,
                    "moving_speed": MOVING_SPEED,
                    "server_time_ms": int(time.time() * 1000)
                }
                ws.send(json.dumps(update))
                last_position = ag.current_position.copy() if ag.current_position else None
                last_index = ag._movement_path_index
            
            # Stop if not moving anymore
            if 'moving' not in ag.get_active_states():
                break
    except Exception:
        pass