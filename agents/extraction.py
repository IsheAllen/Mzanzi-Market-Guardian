# agents/extraction.py
from __future__ import annotations
import re
from typing import Dict, Any
from apps.api.models import ExtractedStruct, ListingState

# ---- Common regexes ----
PRICE_RX = re.compile(r"\bR\s?([\d\s.,]+)\b", re.IGNORECASE)
YEAR_RX  = re.compile(r"\b(20[0-4]\d|19\d{2})\b")
KM_RX    = re.compile(r"\b([\d\s.,]+)\s*km\b", re.IGNORECASE)
TRANS_RX = re.compile(r"\b(Automatic|Manual|Auto|MT|AT)\b", re.IGNORECASE)

FUEL_RX  = re.compile(r"\b(Petrol|Diesel|Hybrid|Plug[-\s]?in\s*Hybrid|PHEV|Electric|EV)\b", re.IGNORECASE)
SERVICE_RX = re.compile(
    r"\b(Full\s+Service\s+History|FSH|Service\s+History\s+Available|Complete\s+Service\s+History)\b",
    re.IGNORECASE,
)

# Brand hints (not exhaustive, pragmatic)
CAR_MAKES   = r"BMW|Mercedes|Toyota|Volkswagen|VW|Audi|Ford|Hyundai|Kia|Suzuki|Nissan|Mazda|Renault|Peugeot|Honda|Jeep|Isuzu|Land\s*Rover|Mini|Volvo|Haval"
PHONE_MAKES = r"Apple|Samsung|Huawei|Xiaomi|Oppo|Nokia|Tecno|Infinix|Vivo|Motorola|Sony|Google|Nothing"
LAP_MAKES   = r"Apple|Dell|HP|Lenovo|Acer|Asus|MSI|Razer|Huawei|Microsoft|Samsung|Gigabyte"
APPL_BRANDS = r"Smeg|Defy|Hisense|LG|Bosch|Siemens|Samsung|Phillips|Philips|Kenwood|Russell\s*Hobbs|Miele|Whirlpool|AEG"

MAKE_RX = re.compile(rf"\b({CAR_MAKES}|{PHONE_MAKES}|{LAP_MAKES}|{APPL_BRANDS})\b", re.IGNORECASE)

CURRENCY = "ZAR"

def _to_int(num_str: str | None) -> int | None:
    if not num_str: return None
    s = num_str.replace(" ", "").replace(",", "").replace(".", "")
    try: return int(s)
    except ValueError: return None

def _to_float(num_str: str | None) -> float | None:
    if not num_str: return None
    s = num_str.replace(" ", "").replace(",", "")
    s = s.replace("R", "").strip()
    try: return float(s)
    except ValueError: return None

def _guess_category(text: str) -> str:
    t = text.lower()
    if any(w in t for w in [" km", "automatic", "manual", "sedan", "hatch", "suv", "vin "]):
        return "car"
    if "iphone" in t or "galaxy" in t or "pixel" in t or "phone" in t:
        return "phone"
    if "macbook" in t or "laptop" in t or "thinkpad" in t or "xps" in t or "zenbook" in t:
        return "laptop"
    if any(b.lower() in t for b in ["smeg", "toaster", "kettle", "microwave", "fridge", "dishwasher", "appliance"]):
        return "appliance"
    return "general"

def _clean_model_piece(s: str) -> str:
    s = re.sub(r"\s{2,}", " ", s).strip()
    s = s.replace("|", " ").replace("  ", " ")
    return s[:120]

def _extract_make_model(text: str) -> tuple[str|None, str]:
    """
    Heuristic:
      - find a brand (MAKE_RX)
      - for phones: capture 'iPhone 16 ...', 'Galaxy S23 ...'
      - for laptops: 'MacBook Air/Pro ...', 'XPS 13', 'ThinkPad X1 ...'
      - for appliances: capture token sequence after brand, include model codes like TSF01RDEU
    """
    make = None
    model = ""

    m = MAKE_RX.search(text)
    if m:
        make = m.group(1)
        tail = text[m.end():]
        # Phones
        p = re.search(r"(iPhone\s?[0-9]+(?:\s?(?:Pro Max|Pro|Plus|mini)?)?.{0,40})", tail, re.IGNORECASE)
        if not p and re.search(r"Galaxy\s?[A-Z]?\d{1,3}.*", tail, re.IGNORECASE):
            p = re.search(r"(Galaxy\s?[A-Z]?\d{1,3}(?:\s?(?:Ultra|Plus|FE))?.{0,40})", tail, re.IGNORECASE)
        # Laptops
        l = re.search(r"(MacBook\s?(?:Air|Pro).{0,50})", tail, re.IGNORECASE)
        if not l:
            l = re.search(r"(XPS\s?\d{2}.{0,40}|ThinkPad\s?[A-Z0-9-]+.{0,40}|Zenbook.{0,40}|Spectre.{0,40}|MateBook.{0,40})", tail, re.IGNORECASE)
        # Appliances (grab a compact “codey” token too)
        a = re.search(r"([A-Z0-9-]{4,}\b.*)", tail)

        chosen = p or l or a
        if chosen:
            model = _clean_model_piece(chosen.group(1))
        else:
            # fallback: first pipe/line segment
            model = _clean_model_piece(tail.split("|")[0].split("\n")[0])

    return (make.title().replace("Vw", "VW") if make else None, model)

def _extract_location(text: str) -> str | None:
    # simple: prefer "Craigavon, Sandton"‑like comma pair near end or after "Location:"
    m = re.search(r"Location\s*:\s*([A-Za-z\s\-\.,]+)", text, re.IGNORECASE)
    if m:
        return _clean_model_piece(m.group(1))
    # find last "Town, City"
    m = re.findall(r"\b([A-Z][a-zA-Z]+,\s*[A-Z][a-zA-Z]+)\b", text)
    if m:
        return _clean_model_piece(m[-1])
    return None

def run(state: ListingState) -> Dict[str, Any]:
    """
    Extraction node.
    Works on state.combined_text (which already merges text + OCR if both exist).
    """
    text = (state.combined_text or "").strip()
    if not text:
        return {"struct": state.struct.model_dump()}

    # Price (from text OR OCR — merged already)
    price = None
    pm = PRICE_RX.search(text)
    if pm:
        price = _to_float(pm.group(1))

    # Year
    year = None
    ym = YEAR_RX.search(text)
    if ym:
        year = int(ym.group(1))

    # Mileage
    mileage = None
    mm = KM_RX.search(text)
    if mm:
        mileage = _to_int(mm.group(1))

    # Transmission
    transmission = None
    tm = TRANS_RX.search(text)
    if tm:
        t = tm.group(1).lower()
        transmission = "Automatic" if "auto" in t else "Manual"

    # Fuel
    fuel = None
    fm = FUEL_RX.search(text)
    if fm:
        f = fm.group(1).lower()
        if "plug" in f or "phev" in f:
            fuel = "Plug-in Hybrid"
        elif "hybrid" in f and "plug" not in f:
            fuel = "Hybrid"
        elif "electric" in f or f == "ev":
            fuel = "Electric"
        elif "diesel" in f:
            fuel = "Diesel"
        else:
            fuel = "Petrol"

    # Service history (bool)
    service_history = True if SERVICE_RX.search(text) else None

    # Make/Model & Category
    make, model = _extract_make_model(text)
    category = _guess_category(text)

    # Location
    location = _extract_location(text)

    struct = ExtractedStruct(
        category=category,
        fields={
            "make": make,
            "model": model,
            "year": year,
            "mileage_km": mileage,
            "transmission": transmission,
            "fuel": fuel,
            "service_history": service_history,
        },
        price=price,
        currency=CURRENCY if price is not None else None,
        location=location,
        seller={"handle": None, "phone": None},
        confidence=1.0 if (make or model or price or year) else 0.3,
    )

    return {"struct": struct.model_dump()}