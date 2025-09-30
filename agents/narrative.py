# agents/narrative.py
from __future__ import annotations
from typing import Dict, Any
from apps.api.models import ListingState
from .market import search_market_prices

def _money(v, cur="ZAR"):
    try:
        return f"R {int(round(float(v))):,}".replace(",", " ")
    except:
        return f"{v} {cur}"

def run(state: ListingState) -> Dict[str, Any]:
    struct = state.struct.model_dump()
    fields = struct["fields"]

    # Market sweep (always try when we have make+model)
    market = {"average": None, "samples": [], "query": "", "error": None}
    make, model = fields.get("make"), fields.get("model")
    if (make and model) and len(model.strip()) >= 2:
        market = search_market_prices(make, model)

    # Attach meta so UI can render chips
    meta = {
        "market": market,
        "price_checks": market.get("samples", []),
    }

    # Build AI-style report text (summary + details + conclusion)
    # Paragraph 1: summary
    detected = []
    if fields.get("make"): detected.append(f"Make: {fields['make']}")
    if fields.get("model"): detected.append(f"Model: {fields['model']}")
    if fields.get("year"): detected.append(f"Year: {fields['year']}")
    if struct.get("price") is not None:
        detected.append(f"Price: {_money(struct['price'], struct.get('currency') or 'ZAR')}")
    if struct.get("location"): detected.append(f"Location: {struct['location']}")

    summary = (
        "We analyzed the listing using OCR + structured extraction, then looked up comparable web prices "
        "to estimate market value. "
        f"The item appears to be a {fields.get('year') or ''} {fields.get('make') or ''} {fields.get('model') or ''}.".strip()
    )

    # Paragraph 2: detailed analysis (with market)
    if market.get("average"):
        detail = (
            f"Market comparison: similar results for “{make} {model}” average around "
            f"{_money(market['average'])}. "
            "We computed this from price mentions on trusted retailers/marketplaces. "
            f"Listing specifics detected: {' • '.join(detected)}."
        )
    else:
        detail = (
            "We did not find enough consistent external prices to compute a reliable market average. "
            "Listing specifics detected: " + " • ".join(detected) + "."
        )

    # Paragraph 3: conclusion – the arbiter node will finalize score; we just explain pattern
    conclusion = (
        "The risk score decreases for realistic pricing and concrete specifics (model, year, seller details); "
        "it increases for unusually low prices versus market, vague claims, or missing seller history."
    )

    report_text = {
        "summary": summary,
        "detail": detail,
        "conclusion": conclusion,
    }

    return {"meta": meta, "report": {"url": "/report", "pdf_url": None, **report_text}}