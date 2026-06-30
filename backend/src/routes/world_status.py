from flask import Blueprint, jsonify, current_app, request, Response, stream_with_context
import json
import time

from src.Utils import TimeUtils
from src.ws import sock
from src.AgentStatistics import *

world_status_bp = Blueprint('world_status', __name__, url_prefix='/api/worldstatus')


def _load_world_map() -> dict:
    """Load world map from Sandbox (tiles2D format)."""
    return current_app.config['SANDBOX'].get_map()


@world_status_bp.get('/world-map')
def get_world_map():
    """Get the world map in tiles2D format."""
    return jsonify({
        "data": _load_world_map(),
        "timestamp": TimeUtils.get_current_time(),
        "http_status": 200
    }), 200


@world_status_bp.get('/map-config')
def get_map_config():
    """Get the map configuration (area types, facility definitions, categories)."""
    sandbox = current_app.config['SANDBOX']
    config = sandbox.map.get_config()
    return jsonify({
        "data": config,
        "timestamp": TimeUtils.get_current_time(),
        "http_status": 200
    }), 200


@world_status_bp.get('/time')
def get_time():
    sandbox = current_app.config['SANDBOX']
    data = sandbox.get_time_state()
    return jsonify({
        "data": data,
        "timestamp": TimeUtils.get_current_time(),
        "http_status": 200
    }), 200


@world_status_bp.get('/weather')
def get_weather():
    sandbox = current_app.config['SANDBOX']
    data = {"message": sandbox.get_current_weather()}
    return jsonify({
        "data": data,
        "timestamp": TimeUtils.get_current_time(),
        "http_status": 200
    }), 200


@world_status_bp.post('/weather')
def set_weather():
    sandbox = current_app.config['SANDBOX']
    body = request.get_json(silent=True) or {}
    target = body.get('weather')
    try:
        new_w = sandbox.set_weather(str(target))
    except Exception as e:
        return jsonify({
            "data": {"error": str(e)},
            "timestamp": TimeUtils.get_current_time(),
            "http_status": 400
        }), 400
    return jsonify({
        "data": {"message": new_w, "updated": True},
        "timestamp": TimeUtils.get_current_time(),
        "http_status": 200
    }), 200


@world_status_bp.post('/weather/reload')
def reload_weather():
    sandbox = current_app.config['SANDBOX']
    sandbox.reload_weather_config()
    return jsonify({
        "data": {"reloaded": True},
        "timestamp": TimeUtils.get_current_time(),
        "http_status": 200
    }), 200


@world_status_bp.get('/weather/details')
def weather_details():
    sandbox = current_app.config['SANDBOX']
    data = sandbox.get_weather_details()
    return jsonify({
        "data": data,
        "timestamp": TimeUtils.get_current_time(),
        "http_status": 200
    }), 200


@world_status_bp.get('/weather/history')
def weather_history():
    sandbox = current_app.config['SANDBOX']
    data = sandbox.get_weather_history()
    return jsonify({
        "data": data,
        "timestamp": TimeUtils.get_current_time(),
        "http_status": 200
    }), 200


@world_status_bp.post('/reset')
def reset_env():
    sandbox = current_app.config['SANDBOX']
    new_time = sandbox.reset()
    data = {
        "reset": True,
        "current_time": new_time,
        "time_unit_minutes": sandbox.get_time_unit_minutes(),
        "paused": sandbox.is_paused(),
    }
    return jsonify({
        "data": data,
        "timestamp": TimeUtils.get_current_time(),
        "http_status": 200
    }), 200


@sock.route('/api/worldstatus/time/ws')
def stream_time_ws(ws):
    sandbox = current_app.config['SANDBOX']
    listener = sandbox.register_time_listener()
    try:
        while True:
            payload = listener.get()
            ws.send(json.dumps(payload))
    except Exception:
        pass
    finally:
        sandbox.unregister_time_listener(listener)


@world_status_bp.get('/pause')
def get_pause_state():
    sandbox = current_app.config['SANDBOX']
    data = {"paused": sandbox.is_paused()}
    return jsonify({
        "data": data,
        "timestamp": TimeUtils.get_current_time(),
        "http_status": 200
    }), 200


@world_status_bp.post('/pause')
def set_pause_state():
    sandbox = current_app.config['SANDBOX']
    body = request.get_json(silent=True) or {}
    action = body.get('action')

    if 'paused' in body:
        new_state = sandbox.set_paused(bool(body['paused']))
    elif action == 'toggle':
        new_state = sandbox.toggle_paused()
    else:
        return jsonify({
            "data": {"error": "Missing 'paused' boolean or action=toggle"},
            "timestamp": TimeUtils.get_current_time(),
            "http_status": 400
        }), 400

    data = {"paused": new_state}
    return jsonify({
        "data": data,
        "timestamp": TimeUtils.get_current_time(),
        "http_status": 200
    }), 200


@world_status_bp.get('/weather/stream')
def stream_weather():
    def event_stream():
        last = None
        while True:
            sandbox = current_app.config['SANDBOX']
            current = sandbox.get_current_weather()
            if current != last:
                payload = {"weather": current}
                yield f"data: {json.dumps(payload)}\n\n"
                last = current
            else:
                yield "event: heartbeat\ndata: {}\n\n"
            time.sleep(5)
    headers = {
        'Cache-Control': 'no-cache',
        'X-Accel-Buffering': 'no',
    }
    return Response(stream_with_context(event_stream()), mimetype='text/event-stream', headers=headers)
