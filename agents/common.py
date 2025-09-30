# agents/common.py
from typing import Any, Mapping

def to_dict(state: Any) -> dict:
    """
    Accepts a Pydantic BaseModel (with .model_dump) or a dict-like mapping.
    Returns a plain dict copy. Safe fallback to {}.
    """
    if hasattr(state, "model_dump"):
        try:
            return state.model_dump()
        except Exception:
            pass
    if isinstance(state, Mapping):
        return dict(state)
    return {}