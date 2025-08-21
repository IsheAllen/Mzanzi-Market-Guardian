from pydantic import BaseModel
from typing import Optional, Any, Dict, List

class Raw(BaseModel):
    html: Optional[str] = None
    ocr_text: Optional[str] = None
    meta: Dict[str, Any] = {}

class Struct(BaseModel):
    category: Optional[str] = None
    fields: Dict[str, Any] = {}
    price: Optional[float] = None
    currency: Optional[str] = None
    location: Optional[str] = None
    seller: Dict[str, Any] = {}
    confidence: float = 0.0

class OSINT(BaseModel):
    factors: List[Dict[str, Any]] = []
    evidence: List[Dict[str, Any]] = []

class Comps(BaseModel):
    items: List[Dict[str, Any]] = []
    stats: Dict[str, Any] = {}

class Risk(BaseModel):
    score: int = 0
    label: Optional[str] = None
    rationale: List[str] = []

class Report(BaseModel):
    url: Optional[str] = None
    pdf_url: Optional[str] = None

class Budget(BaseModel):
    tokens_used: int = 0
    api_spend: float = 0.0

class ListingState(BaseModel):
    input: Dict[str, Any]
    raw: Raw = Raw()
    struct: Struct = Struct()
    osint: OSINT = OSINT()
    comps: Comps = Comps()
    risk: Risk = Risk()
    report: Report = Report()
    budget: Budget = Budget()
    traces: Dict[str, Any] = {}