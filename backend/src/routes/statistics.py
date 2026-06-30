

from flask import Blueprint, jsonify, current_app, request, Response, stream_with_context
import json
import time
import base64
import io
import os
from datetime import datetime

from src.Utils import TimeUtils
from src.ws import sock
from src.AgentStatistics import *

statistics_bp = Blueprint('statistics', __name__, url_prefix='/api/statistics')


def _resolve_agent(sandbox):
    agent_id_raw = (request.args.get('agent_id') or request.args.get('user_id') or '').strip()
    agent_name = (request.args.get('agent_name') or request.args.get('name') or '').strip()

    if agent_id_raw:
        try:
            agent_id = int(agent_id_raw)
        except Exception:
            return None, jsonify({
                "data": {"error": "agent_id must be an integer"},
                "timestamp": TimeUtils.get_current_time(),
                "http_status": 400
            }), 400
        agent = sandbox.get_agent(agent_id)
        if agent is None:
            return None, jsonify({
                "data": {"error": "agent not found"},
                "timestamp": TimeUtils.get_current_time(),
                "http_status": 404
            }), 404
        return agent, None

    if agent_name:
        manager = getattr(sandbox, 'agent_manager', None)
        agent = manager.get_agent_by_name(agent_name) if manager else None
        if agent is None:
            return None, jsonify({
                "data": {"error": "agent not found"},
                "timestamp": TimeUtils.get_current_time(),
                "http_status": 404
            }), 404
        return agent, None

    return None, None


def _resolve_agent_from_payload(payload: dict, sandbox):
    agent_id_raw = str(payload.get('agent_id') or payload.get('user_id') or '').strip()
    agent_name = str(payload.get('agent_name') or payload.get('name') or '').strip()

    if agent_id_raw:
        try:
            agent_id = int(agent_id_raw)
        except Exception:
            return None, {
                "data": {"error": "agent_id must be an integer"},
                "timestamp": TimeUtils.get_current_time(),
                "http_status": 400
            }, 400
        agent = sandbox.get_agent(agent_id)
        if agent is None:
            return None, {
                "data": {"error": "agent not found"},
                "timestamp": TimeUtils.get_current_time(),
                "http_status": 404
            }, 404
        return agent, None, None

    if agent_name:
        manager = getattr(sandbox, 'agent_manager', None)
        agent = manager.get_agent_by_name(agent_name) if manager else None
        if agent is None:
            return None, {
                "data": {"error": "agent not found"},
                "timestamp": TimeUtils.get_current_time(),
                "http_status": 404
            }, 404
        return agent, None, None

    return None, None, None


def _all_agents(sandbox):
    manager = getattr(sandbox, 'agent_manager', None)
    return list(getattr(manager, 'agents', []) or [])


def _safe_filename(value: str) -> str:
    cleaned = ''.join(ch if ch.isalnum() or ch in ('-', '_') else '_' for ch in value)
    return cleaned.strip('_') or 'agent'


def _ensure_stats_dir(app_root: str) -> str:
    target_dir = os.path.join(app_root, 'database', 'agent_statistic')
    os.makedirs(target_dir, exist_ok=True)
    return target_dir


def _plot_and_encode(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format='png', bbox_inches='tight')
    buf.seek(0)
    return base64.b64encode(buf.read()).decode('utf-8')


def _save_plot(fig, file_path: str):
    fig.savefig(file_path, format='png', bbox_inches='tight')
    return file_path


# For evaluation
@statistics_bp.get('/happiness_variance')
def get_happiness_variance():
    '''Get mean of happiness variance across all agents'''
    sandbox = current_app.config['SANDBOX']
    agents = sandbox.agent_manager.agents
    variances = [calculate_happiness_variance(agent) for agent in agents]
    mean_variance = sum(variances) / len(variances)
    data = {"mean_happiness_variance": mean_variance}
    return jsonify({
        "data": data,
        "timestamp": TimeUtils.get_current_time(),
        "http_status": 200
    }), 200

@statistics_bp.get('/relationship_variance')
def get_relationship_variance():
    '''Get mean of relationship variance across all agents'''
    sandbox = current_app.config['SANDBOX']
    agents = sandbox.agent_manager.agents
    variances = [calculate_relationship_variance(agent) for agent in agents]
    mean_variance = sum(variances) / len(variances)
    data = {"mean_relationship_variance": mean_variance}
    return jsonify({
        "data": data,
        "timestamp": TimeUtils.get_current_time(),
        "http_status": 200
    }), 200


@statistics_bp.get('/happiness/mean')
def get_happiness_mean():
    sandbox = current_app.config['SANDBOX']
    agent, error = _resolve_agent(sandbox)
    if error is not None:
        return error

    if agent is not None:
        scores = get_happiness_scores(agent)
        data = {
            "scope": "agent",
            "agent": {"user_id": agent.user_id, "name": agent.name},
            "mean_happiness": calculate_mean(scores),
            "count": len(scores)
        }
    else:
        agents = _all_agents(sandbox)
        all_scores = []
        for ag in agents:
            all_scores.extend(get_happiness_scores(ag))
        data = {
            "scope": "all",
            "mean_happiness": calculate_mean(all_scores),
            "count": len(all_scores)
        }

    return jsonify({
        "data": data,
        "timestamp": TimeUtils.get_current_time(),
        "http_status": 200
    }), 200


@statistics_bp.get('/happiness/variance')
def get_happiness_variance_scope():
    sandbox = current_app.config['SANDBOX']
    agent, error = _resolve_agent(sandbox)
    if error is not None:
        return error

    if agent is not None:
        scores = get_happiness_scores(agent)
        data = {
            "scope": "agent",
            "agent": {"user_id": agent.user_id, "name": agent.name},
            "happiness_variance": calculate_variance(scores),
            "count": len(scores)
        }
    else:
        agents = _all_agents(sandbox)
        all_scores = []
        for ag in agents:
            all_scores.extend(get_happiness_scores(ag))
        data = {
            "scope": "all",
            "happiness_variance": calculate_variance(all_scores),
            "count": len(all_scores)
        }

    return jsonify({
        "data": data,
        "timestamp": TimeUtils.get_current_time(),
        "http_status": 200
    }), 200


@statistics_bp.get('/happiness/scores')
def get_happiness_scores_scope():
    sandbox = current_app.config['SANDBOX']
    agent, error = _resolve_agent(sandbox)
    if error is not None:
        return error

    if agent is not None:
        scores = get_happiness_scores(agent)
        data = {
            "scope": "agent",
            "agent": {"user_id": agent.user_id, "name": agent.name},
            "count": len(scores),
            "scores": scores
        }
    else:
        agents = _all_agents(sandbox)
        payload_agents = []
        total_count = 0
        for ag in agents:
            scores = get_happiness_scores(ag)
            total_count += len(scores)
            payload_agents.append({
                "user_id": ag.user_id,
                "name": ag.name,
                "count": len(scores),
                "scores": scores
            })
        data = {
            "scope": "all",
            "total_count": total_count,
            "agents": payload_agents
        }

    return jsonify({
        "data": data,
        "timestamp": TimeUtils.get_current_time(),
        "http_status": 200
    }), 200


@statistics_bp.get('/relationships/mean')
def get_relationship_mean():
    sandbox = current_app.config['SANDBOX']
    agent, error = _resolve_agent(sandbox)
    if error is not None:
        return error

    if agent is not None:
        scores = get_relationship_scores(agent)
        data = {
            "scope": "agent",
            "agent": {"user_id": agent.user_id, "name": agent.name},
            "mean_relationship_score": calculate_mean(scores),
            "count": len(scores)
        }
    else:
        agents = _all_agents(sandbox)
        all_scores = []
        for ag in agents:
            all_scores.extend(get_relationship_scores(ag))
        data = {
            "scope": "all",
            "mean_relationship_score": calculate_mean(all_scores),
            "count": len(all_scores)
        }

    return jsonify({
        "data": data,
        "timestamp": TimeUtils.get_current_time(),
        "http_status": 200
    }), 200


@statistics_bp.get('/relationships/variance')
def get_relationship_variance_scope():
    sandbox = current_app.config['SANDBOX']
    agent, error = _resolve_agent(sandbox)
    if error is not None:
        return error

    if agent is not None:
        scores = get_relationship_scores(agent)
        data = {
            "scope": "agent",
            "agent": {"user_id": agent.user_id, "name": agent.name},
            "relationship_variance": calculate_variance(scores),
            "count": len(scores)
        }
    else:
        agents = _all_agents(sandbox)
        all_scores = []
        for ag in agents:
            all_scores.extend(get_relationship_scores(ag))
        data = {
            "scope": "all",
            "relationship_variance": calculate_variance(all_scores),
            "count": len(all_scores)
        }

    return jsonify({
        "data": data,
        "timestamp": TimeUtils.get_current_time(),
        "http_status": 200
    }), 200


@statistics_bp.get('/relationships/scores')
def get_relationship_scores_scope():
    sandbox = current_app.config['SANDBOX']
    agent, error = _resolve_agent(sandbox)
    if error is not None:
        return error

    if agent is not None:
        scores = get_relationship_scores(agent)
        data = {
            "scope": "agent",
            "agent": {"user_id": agent.user_id, "name": agent.name},
            "count": len(scores),
            "scores": scores
        }
    else:
        agents = _all_agents(sandbox)
        payload_agents = []
        total_count = 0
        for ag in agents:
            scores = get_relationship_scores(ag)
            total_count += len(scores)
            payload_agents.append({
                "user_id": ag.user_id,
                "name": ag.name,
                "count": len(scores),
                "scores": scores
            })
        data = {
            "scope": "all",
            "total_count": total_count,
            "agents": payload_agents
        }

    return jsonify({
        "data": data,
        "timestamp": TimeUtils.get_current_time(),
        "http_status": 200
    }), 200


@statistics_bp.post('/chart')
def plot_statistics_chart():
    """
    Request body (JSON):
      {
        "stat_type": "happiness" | "relationship",
        "metric": "scores" | "variance" | "mean",
        "scope": "agent" | "all" | "all_by_agent",
        "agent_id"?: number,
        "agent_name"?: string,
        "bins"?: number,
        "download"?: boolean
      }
    """
    sandbox = current_app.config['SANDBOX']
    payload = request.get_json(silent=True) or {}

    stat_type = str(payload.get('stat_type') or payload.get('type') or 'happiness').strip().lower()
    metric = str(payload.get('metric') or 'scores').strip().lower()
    scope = str(payload.get('scope') or 'all').strip().lower()
    bins = payload.get('bins')
    download = bool(payload.get('download') or payload.get('auto_download') or False)

    if stat_type not in ('happiness', 'relationship'):
        return jsonify({
            "data": {"error": "stat_type must be happiness or relationship"},
            "timestamp": TimeUtils.get_current_time(),
            "http_status": 400
        }), 400

    if metric not in ('scores', 'variance', 'mean'):
        return jsonify({
            "data": {"error": "metric must be scores, variance, or mean"},
            "timestamp": TimeUtils.get_current_time(),
            "http_status": 400
        }), 400

    if scope not in ('agent', 'all', 'all_by_agent'):
        return jsonify({
            "data": {"error": "scope must be agent, all, or all_by_agent"},
            "timestamp": TimeUtils.get_current_time(),
            "http_status": 400
        }), 400

    agent = None
    if scope == 'agent':
        agent, error, status = _resolve_agent_from_payload(payload, sandbox)
        if error is not None:
            return jsonify(error), status
        if agent is None:
            return jsonify({
                "data": {"error": "agent_id or agent_name is required for scope=agent"},
                "timestamp": TimeUtils.get_current_time(),
                "http_status": 400
            }), 400

    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except Exception:
        return jsonify({
            "data": {"error": "matplotlib is required for chart plotting"},
            "timestamp": TimeUtils.get_current_time(),
            "http_status": 500
        }), 500

    fig, ax = plt.subplots(figsize=(8, 4.5))
    title = f"{stat_type} {metric} distribution"

    if stat_type == 'happiness':
        score_fn = get_happiness_scores
        mean_fn = calculate_happiness_mean
        variance_fn = calculate_happiness_variance
    else:
        score_fn = get_relationship_scores
        mean_fn = calculate_relationship_mean
        variance_fn = calculate_relationship_variance

    agents = _all_agents(sandbox)

    if scope == 'agent':
        if metric == 'scores':
            values = score_fn(agent)
            ax.hist(values, bins=20, range=(-10, 10), alpha=0.75, color='#4e79a7')
        elif metric == 'variance':
            value = variance_fn(agent)
            ax.bar([agent.name], [value], color='#59a14f')
        else:
            value = mean_fn(agent)
            ax.bar([agent.name], [value], color='#f28e2b')
        title = f"{stat_type} {metric} for {agent.name}"

    elif scope == 'all':
        if metric == 'scores':
            all_scores = []
            for ag in agents:
                all_scores.extend(score_fn(ag))
            ax.hist(all_scores, bins=20, range=(-10, 10), alpha=0.75, color='#4e79a7')
        elif metric == 'variance':
            values = [variance_fn(ag) for ag in agents]
            ax.hist(values, bins=20, range=(-10, 10), alpha=0.75, color='#59a14f')
        else:
            values = [mean_fn(ag) for ag in agents]
            ax.hist(values, bins=20, range=(-10, 10), alpha=0.75, color='#f28e2b')
        title = f"{stat_type} {metric} distribution (all agents)"

    else:
        if metric == 'scores':
            for ag in agents:
                values = score_fn(ag)
                if not values:
                    continue
                ax.hist(values, bins=20, range=(-10, 10), alpha=0.5, label=ag.name)
            ax.legend(fontsize=8)
        elif metric == 'variance':
            labels = [ag.name for ag in agents]
            values = [variance_fn(ag) for ag in agents]
            ax.bar(labels, values)
            ax.set_xticklabels(labels, rotation=45, ha='right')
        else:
            labels = [ag.name for ag in agents]
            values = [mean_fn(ag) for ag in agents]
            ax.bar(labels, values)
            ax.set_xticklabels(labels, rotation=45, ha='right')
        title = f"{stat_type} {metric} by agent"

    ax.set_title(title)
    ax.set_ylabel('amount')
    ax.set_xlabel(stat_type)

    image_base64 = _plot_and_encode(fig)
    saved_path = None

    if download:
        app_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        target_dir = _ensure_stats_dir(app_root)
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        if scope == 'agent' and agent is not None:
            agent_tag = f"{agent.user_id}_{_safe_filename(agent.name)}"
        else:
            agent_tag = scope
        filename = f"{stat_type}_{metric}_{agent_tag}_{ts}.png"
        saved_path = _save_plot(fig, os.path.join(target_dir, filename))

    plt.close(fig)

    return jsonify({
        "data": {
            "image_base64": image_base64,
            "saved_path": saved_path
        },
        "timestamp": TimeUtils.get_current_time(),
        "http_status": 200
    }), 200