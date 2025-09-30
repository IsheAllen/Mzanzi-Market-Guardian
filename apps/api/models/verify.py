# apps/api/models/verify.py
from typing import Optional, List, Literal, Dict, Any
from pydantic import BaseModel, Field


class Risk(BaseModel):
    score: int
    label: Literal["Low", "Review", "High"]
    rationale: List[str] = Field(default_factory=list)


class Report(BaseModel):
    url: str
    pdf_url: Optional[str] = None


class Fields(BaseModel):
    make: Optional[str] = None
    model: Optional[str] = ""  # Keep as empty string to match your logs
    year: Optional[int] = None
    mileage_km: Optional[int] = None
    transmission: Optional[str] = None
    fuel: Optional[str] = None


class Seller(BaseModel):
    handle: Optional[str] = None
    phone: Optional[str] = None


class ExtractedStruct(BaseModel):
    category: Literal["car", "phone", "general"] = "general"
    fields: Fields = Field(default_factory=Fields)
    price: Optional[float] = None
    currency: Optional[Literal["ZAR", "USD"]] = None
    location: Optional[str] = None
    seller: Seller = Field(default_factory=Seller)
    confidence: float = 0.2  # Match your default


# ----- Graph State Model -----
class ListingState(BaseModel):
    # Core inputs (what ingestion.py expects)
    text: Optional[str] = None
    image_bytes: Optional[bytes] = None
    debug: bool = False
    
    # Processing outputs
    combined_text: Optional[str] = ""
    raw_excerpt: Optional[str] = None
    
    # Analysis results
    struct: ExtractedStruct = Field(default_factory=ExtractedStruct)
    risk: Optional[Risk] = None
    report: Optional[Report] = None
    
    # Debug info
    __debug_ingestion__: Optional[Dict[str, Any]] = None

    class Config:
        # Allow extra fields that nodes might add
        extra = "allow"


# ----- Response model -----
class VerifyResponse(BaseModel):
    combined_text: str
    raw_excerpt: Optional[str] = None
    struct: ExtractedStruct
    risk: Risk
    report: Report
    debug: bool = False
    __debug_ingestion__: Optional[Dict[str, Any]] = None