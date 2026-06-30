"""
Simulation Logger - Captures all backend logs to both console and file.

Three artifacts are created per simulation session:
    simulation_YYYY-MM-DD_HH-MM-SS/           – run folder
        simulation_YYYY-MM-DD_HH-MM-SS.txt      – general simulation log
        simulation_YYYY-MM-DD_HH-MM-SS(conv).txt– conversation-only log
        agent_<name>.jsonl                       – per-agent trajectory/events
"""

import json
import logging
import logging.handlers
import re
import threading
from pathlib import Path
from datetime import datetime
from typing import Any, Dict, List, Optional
import sys


class SimulationLogger:
    """
    Centralized logger for the simulation backend.
    - Outputs to console (stdout)
    - Writes to timestamped log file in database/simulation_log
    - Uses RotatingFileHandler for efficient I/O
    - Includes agent activity, warnings, and system messages
    """
    
    _logger = None
    _log_file = None
    _run_dir: Optional[Path] = None
    _timestamp: Optional[str] = None   # shared timestamp so both files match
    
    @classmethod
    def get_logger(cls, name: str = "Simulator") -> logging.Logger:
        """Get or create the simulation logger."""
        if cls._logger is None:
            cls._logger = cls._create_logger(name)
        return cls._logger
    
    @classmethod
    def _create_logger(cls, name: str) -> logging.Logger:
        """Create and configure the logger with file and console handlers."""
        logger = logging.getLogger(name)
        logger.setLevel(logging.DEBUG)
        
        # Remove existing handlers to avoid duplicates
        logger.handlers.clear()
        
        # Create log file path
        log_dir = Path(__file__).resolve().parent.parent / "database" / "simulation_log"
        log_dir.mkdir(parents=True, exist_ok=True)
        
        # Timestamp for log file (shared with ConversationLogger)
        cls._timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        run_dir = log_dir / f"simulation_{cls._timestamp}"
        run_dir.mkdir(parents=True, exist_ok=True)
        cls._run_dir = run_dir

        log_file = run_dir / f"simulation_{cls._timestamp}.txt"
        cls._log_file = log_file

        # Ensure both base artifacts exist for every run, even if no conversation happens.
        conv_file = run_dir / f"simulation_{cls._timestamp}(conv).txt"
        conv_file.touch(exist_ok=True)
        
        # Log format
        formatter = logging.Formatter(
            '%(asctime)s - %(levelname)s - %(message)s',
            datefmt='%m-%d %H:%M'
        )
        
        # Console handler (stdout)
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
        
        # File handler with rotation (efficient buffering)
        # maxBytes: Rotate when file reaches 50MB
        # backupCount: Keep up to 5 backup logs before deleting
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=50 * 1024 * 1024,  # 50MB
            backupCount=5
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
        
        logger.info(f"Simulation started. Logging to: {log_file}")
        
        return logger
    
    @classmethod
    def get_log_file(cls) -> Path:
        """Get the current simulation log file path."""
        if cls._log_file is None:
            cls.get_logger()
        return cls._log_file

    @classmethod
    def get_run_dir(cls) -> Path:
        """Get the current simulation run directory."""
        if cls._run_dir is None:
            cls.get_logger()
        return cls._run_dir

    @classmethod
    def get_conv_log_file(cls) -> Path:
        """Get (and lazily create) the conversation log file path."""
        if cls._log_file is None:
            cls.get_logger()   # ensures _timestamp is set
        return cls.get_run_dir() / f"simulation_{cls._timestamp}(conv).txt"


class AgentTrajectoryLogger:
    """Per-agent trajectory/event logger for qualitative and pattern analysis."""

    _lock = threading.Lock()

    @staticmethod
    def _safe_name(name: str) -> str:
        return re.sub(r"[^A-Za-z0-9_.-]+", "_", str(name or "unknown")).strip("_") or "unknown"

    @classmethod
    def _get_file(cls, agent_name: str) -> Path:
        run_dir = SimulationLogger.get_run_dir()
        safe_name = cls._safe_name(agent_name)
        return run_dir / f"agent_{safe_name}.jsonl"

    @classmethod
    def _write(cls, agent_name: str, payload: Dict[str, Any]) -> None:
        path = cls._get_file(agent_name)
        with cls._lock:
            try:
                with open(path, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(payload, ensure_ascii=False) + "\n")
            except Exception as exc:
                print(f"[AgentTrajectoryLogger] Write error for {agent_name}: {exc}", file=sys.stderr)

    @staticmethod
    def _relationship_stats(relationships: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
        by_type: Dict[str, int] = {}
        scored: List[tuple[str, float, str]] = []

        for other_name, rel in (relationships or {}).items():
            if not isinstance(rel, dict):
                continue
            rel_type = str(rel.get("relationship_type", "unknown"))
            by_type[rel_type] = by_type.get(rel_type, 0) + 1

            score = rel.get("relationship_score")
            if isinstance(score, (int, float)):
                scored.append((str(other_name), float(score), rel_type))

        scored_sorted = sorted(scored, key=lambda x: x[1])
        weakest = scored_sorted[0] if scored_sorted else None
        strongest = scored_sorted[-1] if scored_sorted else None

        avg_score = None
        if scored:
            avg_score = sum(s for _, s, _ in scored) / len(scored)

        return {
            "known_count": len(relationships or {}),
            "by_type": by_type,
            "scored_count": len(scored),
            "avg_score": avg_score,
            "strongest": (
                {
                    "agent": strongest[0],
                    "score": strongest[1],
                    "type": strongest[2],
                }
                if strongest
                else None
            ),
            "weakest": (
                {
                    "agent": weakest[0],
                    "score": weakest[1],
                    "type": weakest[2],
                }
                if weakest
                else None
            ),
        }

    @classmethod
    def log_snapshot(cls, agent: Any, timestamp: str) -> None:
        """Log one structured snapshot for an agent on each simulation time-unit tick."""
        if not agent:
            return

        payload = {
            "timestamp": timestamp,
            "kind": "snapshot",
            "agent": getattr(agent, "name", None),
            "state": {
                "position": getattr(agent, "current_position", None),
                "venue": getattr(agent, "current_venue", None),
                "movement": dict(getattr(agent, "movement_state", {}) or {}),
                "activity": dict(getattr(agent, "activity_state", {}) or {}),
                "conversation": dict(getattr(agent, "conversation_state", {}) or {}),
            },
            "relationships": cls._relationship_stats(
                getattr(agent, "relationships", {}) or {}
            ),
        }
        cls._write(getattr(agent, "name", "unknown"), payload)

    @classmethod
    def log_event(
        cls,
        agent_name: str,
        timestamp: str,
        event_type: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        payload = {
            "timestamp": timestamp,
            "kind": "event",
            "agent": agent_name,
            "event_type": event_type,
            "details": details or {},
        }
        cls._write(agent_name, payload)


# ---------------------------------------------------------------------------
# Conversation Logger  –  writes to the dedicated (conv) file
# ---------------------------------------------------------------------------

class ConversationLogger:
    """
    Writes structured conversation sections to a dedicated conversation log file
    (simulation_YYYY-MM-DD_HH-MM-SS(conv).txt).

    Section format
    --------------
    ================================================================================
    [CONV] CONVERSATION #<id> STARTED
      Participants : Alice, Bob
      Started At   : 2026-01-01 16:30:00
    ================================================================================
      [16:30:05] Alice → Bob : "Hello!"
      [16:30:10] Bob → Alice : "Hey!"
    --------------------------------------------------------------------------------
      [16:31:00] >> Calvin joined  |  Active: Alice, Bob, Calvin
    --------------------------------------------------------------------------------
      [16:31:05] Alice → group : "Hi Calvin!"
    ================================================================================
    [CONV] CONVERSATION #<id> ENDED
      All Participants : Alice, Bob, Calvin
      Ended At         : 2026-01-01 16:32:00
      Reason           : participant_left
      Total Messages   : 5
    ================================================================================
    """

    _lock = threading.Lock()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _get_file() -> Optional[Path]:
        return SimulationLogger.get_conv_log_file()

    @classmethod
    def _write(cls, lines: List[str]) -> None:
        """Append *lines* to the conversation log file, thread-safely."""
        path = cls._get_file()
        if path is None:
            return
        block = "\n".join(lines) + "\n"
        with cls._lock:
            try:
                with open(path, "a", encoding="utf-8") as fh:
                    fh.write(block)
            except Exception as exc:
                print(f"[ConversationLogger] Write error: {exc}", file=sys.stderr)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @classmethod
    def log_start(
        cls,
        conv_id: int,
        participants: List[str],
        started_at: str,
    ) -> None:
        """Log the opening of a new conversation."""
        sep = "=" * 80
        participants_str = ", ".join(participants)
        lines = [
            "",
            sep,
            f"[CONV] CONVERSATION #{conv_id} STARTED",
            f"  Participants : {participants_str}",
            f"  Started At   : {started_at}",
            sep,
        ]
        cls._write(lines)

    @classmethod
    def log_message(
        cls,
        conv_id: int,
        sender: str,
        recipient: str,
        message: str,
        timestamp: str,
        addressed_to: Optional[str] = None,
    ) -> None:
        """Log a single dialogue line."""
        if recipient == "group":
            target = f"{addressed_to} (in group)" if addressed_to else "group"
        else:
            target = recipient

        try:
            time_part = timestamp.split(" ")[1] if " " in timestamp else timestamp
        except Exception:
            time_part = timestamp

        line = f"  [{time_part}] {sender} → {target} : \"{message}\"  [conv #{conv_id}]"
        cls._write([line])

    @classmethod
    def log_participant_joined(
        cls,
        conv_id: int,
        new_participant: str,
        active_participants: List[str],
        timestamp: str,
        is_rejoin: bool = False,
    ) -> None:
        """Log a participant joining (or rejoining) an ongoing conversation."""
        try:
            time_part = timestamp.split(" ")[1] if " " in timestamp else timestamp
        except Exception:
            time_part = timestamp

        verb = "rejoined" if is_rejoin else "joined"
        active_str = ", ".join(active_participants)
        sep = "-" * 80
        lines = [
            sep,
            f"  [{time_part}] >> {new_participant} {verb} (conv #{conv_id})  |  Active: {active_str}",
            sep,
        ]
        cls._write(lines)

    @classmethod
    def log_participant_left(
        cls,
        conv_id: int,
        agent_name: str,
        remaining: List[str],
        timestamp: str,
    ) -> None:
        """Log a participant leaving a conversation."""
        try:
            time_part = timestamp.split(" ")[1] if " " in timestamp else timestamp
        except Exception:
            time_part = timestamp

        remaining_str = ", ".join(remaining) if remaining else "(none)"
        sep = "-" * 80
        lines = [
            sep,
            f"  [{time_part}] << {agent_name} left (conv #{conv_id})  |  Remaining: {remaining_str}",
            sep,
        ]
        cls._write(lines)

    @classmethod
    def log_decision(
        cls,
        conv_id: int,
        agent_name: str,
        decision_type: str,
        reason: str,
        timestamp: str,
    ) -> None:
        """Log an agent's decision (join / leave / silence) with reason."""
        try:
            time_part = timestamp.split(" ")[1] if " " in timestamp else timestamp
        except Exception:
            time_part = timestamp

        label = {
            "join": "JOIN",
            "leave": "LEAVE",
            "leave_willingness": "LEAVE (willingness)",
            "no_reply": "NO REPLY → LEAVE",
            "silence": "SILENCE",
        }.get(decision_type, decision_type.upper())

        line = f"  [{time_part}] ** {agent_name} decision: {label} (conv #{conv_id})  |  Reason: {reason}"
        cls._write([line])

    @classmethod
    def log_end(
        cls,
        conv_id: int,
        all_participants: List[str],
        ended_at: str,
        reason: Optional[str],
        message_count: int,
    ) -> None:
        """Log the closing of a conversation with a summary."""
        sep = "=" * 80
        participants_str = ", ".join(all_participants)
        reason_str = reason or "natural end"
        lines = [
            sep,
            f"[CONV] CONVERSATION #{conv_id} ENDED",
            f"  All Participants : {participants_str}",
            f"  Ended At         : {ended_at}",
            f"  Reason           : {reason_str}",
            f"  Total Messages   : {message_count}",
            sep,
            "",
        ]
        cls._write(lines)


# Export convenience functions for easy usage
def get_logger(name: str = "Simulator") -> logging.Logger:
    """Get the simulation logger."""
    return SimulationLogger.get_logger(name)


def log_info(message: str):
    """Log an info-level message."""
    get_logger().info(message)


def log_warning(message: str):
    """Log a warning-level message."""
    get_logger().warning(message)


def log_error(message: str):
    """Log an error-level message."""
    get_logger().error(message)


def log_debug(message: str):
    """Log a debug-level message."""
    get_logger().debug(message)
