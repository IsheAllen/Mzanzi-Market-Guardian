# agents/state.py
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List


class RawInput(BaseModel):
    url: Optional[str] = None
    html: Optional[str] = None
    image_bytes: Optional[bytes] = None
    image_mime: Optional[str] = None
    ocr_text: Optional[str] = None
    meta: Dict[str, Any] = Field(default_factory=dict)


class ExtractedStruct(BaseModel):
    category: Optional[str] = None
    fields: Dict[str, Any] = Field(default_factory=dict)
    price: Optional[float] = None
    currency: Optional[str] = None
    location: Optional[str] = None
    seller: Dict[str, Any] = Field(default_factory=dict)
    confidence: float = 0.0


class Risk(BaseModel):
    score: int = 55
    label: str = "Review"
    rationale: List[str] = Field(default_factory=lambda: ["init"])


class Report(BaseModel):
    url: Optional[str] = None
    pdf_url: Optional[str] = None


class ListingState(BaseModel):
    text: Optional[str] = None
    image_bytes: Optional[bytes] = None

    struct: Optional[ExtractedStruct] = None
    risk: Optional[Risk] = None
    report: Optional[Report] = None

    context: dict = {}  # for ingestion notes/debugging