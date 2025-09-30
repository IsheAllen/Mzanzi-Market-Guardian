# agents/arbiter.py
from __future__ import annotations
from typing import Dict, Any
from apps.api.models import ListingState, Risk

def _to_dict(obj: Any) -> Dict[str, Any]:
    """Return a plain dict for Pydantic/BaseModel or already-dicts."""
    if obj is None:
        return {}
    # Pydantic v2
    if hasattr(obj, "model_dump"):
        try:
            return obj.model_dump()
        except Exception:
            pass
    # Pydantic v1 / dataclass-like
    if hasattr(obj, "dict"):
        try:
            return obj.dict()
        except Exception:
            pass
    if isinstance(obj, dict):
        return obj
    # Last resort: nothing fatal, but keep going
    return {}

def _clamp(x, lo, hi): 
    return max(lo, min(hi, x))

def _label(score: int) -> str:
    if score <= 30:
        return "Low"
    if score >= 65:
        return "High"
    return "Review"

def run(state: ListingState) -> Dict[str, Any]:
    # Accept both dict and Pydantic instances
    s = _to_dict(getattr(state, "struct", None))
    fields = _to_dict(s.get("fields"))

    category = (s.get("category") or "general").lower()

    price    = s.get("price")
    make     = fields.get("make")
    model    = (fields.get("model") or "").strip()
    year     = fields.get("year")
    mileage  = fields.get("mileage_km")
    trans    = fields.get("transmission")
    fuel     = fields.get("fuel")
    svc      = fields.get("service_history")

    # Start from neutral
    score = 55
    rationale: list[str] = []

    # universal positives (from either text or OCR since they’re merged upstream)
    if price is not None:
        score -= 8
        rationale.append("has_price")
    if make:
        score -= 5
        rationale.append("has_make")
    if model:
        score -= 5
        rationale.append("has_model")
    if year:
        score -= 2
        rationale.append("has_year")

    # Category‑specific weighting
    if category == "car":
        if mileage is not None:
            score -= 3; rationale.append("has_mileage")
        if trans:
            score -= 3; rationale.append("has_transmission")
        if fuel:
            score -= 3; rationale.append("has_fuel")
        if svc is True:
            score -= 8; rationale.append("has_service_history")
        if price is not None and price < 60000:
            score += 8; rationale.append("price_suspicious_low_for_car")
    elif category in ("phone", "laptop", "appliance"):
        if make and model:
            score -= 4; rationale.append("complete_identity")
        if price is not None and price < 200:
            score += 6; rationale.append("price_suspiciously_tiny")
    else:
        if make and model:
            score -= 2; rationale.append("complete_identity")

    score = _clamp(int(round(score)), 0, 100)
    risk = Risk(score=score, label=_label(score), rationale=rationale)
    return {"risk": risk.model_dump()}