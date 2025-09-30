# apps/api/models/types.py
from __future__ import annotations
from typing import Optional, Literal, Dict, Any
from pydantic import BaseModel, Field

class Seller(BaseModel):
    handle: Optional[str] = None
    phone: Optional[str] = None

class Fields(BaseModel):
    make: Optional[str] = None
    model: str = ""
    year: Optional[int] = None
    mileage_km: Optional[int] = None
    transmission: Optional[str] = None
    fuel: Optional[str] = None
    service_history: Optional[bool] = None  # <-- NEW

class ExtractedStruct(BaseModel):
    category: Literal["car", "phone", "laptop", "appliance", "general"] = "general"
    fields: Fields = Field(default_factory=Fields)
    price: Optional[float] = None
    currency: Optional[str] = None
    location: Optional[str] = None
    seller: Seller = Field(default_factory=Seller)
    confidence: float = 0.2

class Risk(BaseModel):
    score: int = 55
    label: Literal["Low", "Review", "High"] = "Review"
    rationale: list[str] = Field(default_factory=list)

class Report(BaseModel):
    url: str = "/report"
    pdf_url: Optional[str] = None

class ListingState(BaseModel):
    text: Optional[str] = None
    image_bytes: Optional[bytes] = None
    debug: bool = False

    combined_text: str = ""
    raw_excerpt: Optional[str] = None

    struct: ExtractedStruct = Field(default_factory=ExtractedStruct)
    risk: Risk = Field(default_factory=Risk)
    report: Report = Field(default_factory=Report)

    __debug_ingestion__: Optional[Dict[str, Any]] = None

    class Config:
        extra = "allow"