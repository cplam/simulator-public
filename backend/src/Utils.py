# some self-defined tools that will be used in multiple place
from datetime import datetime
from typing import Any, Optional

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

class TimeUtils:
    @staticmethod
    def parse_human_time(s: Optional[str]) -> Optional[datetime]:
        if not s or not isinstance(s, str):
            return None
        # Accept strings like "2025-10-10 16:00"
        return datetime.strptime(s, "%Y-%m-%d %H:%M")

    @staticmethod
    def format_short_time(dt: datetime) -> str:
        return dt.strftime("%m-%d %H:%M")
    
    @staticmethod
    def format_human_time(dt: datetime) -> str:
        return dt.strftime("%m-%d %H:%M (%A)")

    @staticmethod
    def get_current_time() -> str:
        return TimeUtils.format_short_time(datetime.now())
    
    @staticmethod
    def strptime(s: str) -> Optional[datetime]:
        try:
            return datetime.strptime(s,"%Y-%m-%d %H:%M:%S")
        except Exception:
            return datetime.strptime(s,"%H:%M")

class JsonUtils:
    @staticmethod
    def to_dict(obj: Any) -> Any:
        # None and primitive types
        if obj is None:
            return None
        if isinstance(obj, (str, int, float, bool)):
            return obj

        # dict -> convert values
        if isinstance(obj, dict):
            return {k: JsonUtils.to_dict(v) for k, v in obj.items()}

        # sequences -> convert to list
        if isinstance(obj, (list, tuple, set)):
            return [JsonUtils.to_dict(v) for v in obj]

        # datetime-like -> isoformat
        try:
            iso = getattr(obj, 'isoformat', None)
            if callable(iso):
                return iso()
        except Exception:
            pass

        # objects with __dict__ -> convert their attributes
        if hasattr(obj, '__dict__'):
            out = {}
            for key, value in getattr(obj, '__dict__').items():
                # skip private attributes by default? keep them to preserve state
                out[key] = JsonUtils.to_dict(value)
            return out

        # fallback: try to coerce to string for unknown types
        try:
            return str(obj)
        except Exception:
            return obj

    @staticmethod
    def extract_json(text: str) -> Any:
        import json
        try:
            text = str(text).strip()
            if '```json' in text:
                start = text.find('```json') + 7
                end = text.find('```', start)
                text = text[start:end].strip()
            elif '```' in text:
                start = text.find('```') + 3
                end = text.find('```', start)
                text = text[start:end].strip()
            return json.loads(text)
        except Exception:
            return None
        