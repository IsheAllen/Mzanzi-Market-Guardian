# apps/api/routes/verify.py
from fastapi import APIRouter, Request, UploadFile, File, Form, Response
from fastapi.responses import JSONResponse, HTMLResponse
from typing import Optional, Dict, Any
import logging, time, uuid, html

from agents.graph import graph

router = APIRouter()
logger = logging.getLogger(__name__)

REPORT_STORE: Dict[str, Dict[str, Any]] = {}
REPORT_TTL_SEC = 30 * 60

def _now() -> float: return time.time()
def _cleanup_reports():
    cutoff = _now() - REPORT_TTL_SEC
    for rid in list(REPORT_STORE.keys()):
        if REPORT_STORE[rid].get("_ts",0) < cutoff:
            REPORT_STORE.pop(rid, None)
def _save_report(p: Dict[str, Any]) -> str:
    _cleanup_reports()
    rid = uuid.uuid4().hex
    REPORT_STORE[rid] = {"_ts": _now(), "payload": p}
    return rid
def _load_report(rid: str) -> Optional[Dict[str, Any]]:
    _cleanup_reports()
    rec = REPORT_STORE.get(rid)
    return rec.get("payload") if rec else None

def _clean_for_json(obj):
    if obj is None: return None
    if isinstance(obj, (str,int,float,bool)): return obj
    if isinstance(obj, bytes): return None
    if isinstance(obj, dict): return {k:_clean_for_json(v) for k,v in obj.items()}
    if isinstance(obj, (list,tuple,set)): return [_clean_for_json(v) for v in obj]
    for attr in ("model_dump","dict"):
        if hasattr(obj, attr):
            try: return _clean_for_json(getattr(obj, attr)())
            except Exception: pass
    return str(obj)

def _fmt_money(v, cur="ZAR"):
    try: return f"R {int(round(float(v),0)):,}".replace(",", " ")
    except Exception: return str(v)

def _build_ai_report_text(p: Dict[str, Any]) -> Dict[str,str]:
    s = (p.get("struct") or {})
    f = (s.get("fields") or {})
    meta = (p.get("meta") or {})
    market = (meta.get("market") or {})
    checks = (meta.get("price_checks") or [])
    risk = (p.get("risk") or {})

    # Summary
    headline = " ".join(str(x) for x in [f.get("year"), f.get("make"), f.get("model")] if x)
    summary = f"We analyzed the listing using OCR + structured extraction, then cross‑checked against live web prices to estimate market value. The item appears to be a {headline or 'product'}{(' in ' + s.get('location')) if s.get('location') else ''}."

    # Detailed analysis (3 paras)
    if market.get("ok"):
        mtxt = f"{_fmt_money(market.get('avg'))} (min {_fmt_money(market.get('min'))}, max {_fmt_money(market.get('max'))}, {market.get('count')} samples)"
        p1 = f"Market comparison: similar items typically sell around {mtxt}. The listing price is {(_fmt_money(s.get('price')) if s.get('price') is not None else '—')}."
    else:
        p1 = "We couldn’t compute a reliable market average from search results yet. Provide a link or clearer product details to improve the estimate."

    # details line
    details = []
    for k, v in [
        ("Make", f.get("make")),
        ("Model", f.get("model")),
        ("Year", f.get("year")),
        ("Mileage (km)", f.get("mileage_km") if s.get("category")=="car" else None),
        ("Transmission", f.get("transmission") if s.get("category")=="car" else None),
        ("Price", _fmt_money(s.get("price")) if s.get("price") is not None else None),
        ("Currency", s.get("currency")),
        ("Location", s.get("location")),
    ]:
        if v not in (None,""): details.append(f"{k}: {v}")
    p2 = f"Listing specifics detected: {' • '.join(details) if details else '—'}. Values come from OCR (images) and pattern parsing (text). Missing basics (e.g., VIN/service history for cars; IMEI/serial + receipt for electronics; warranty/retailer for appliances) increase uncertainty."
    rationale = ", ".join((risk.get("rationale") or [])) or "—"
    p3 = f"Signals influencing the score: {rationale}."

    # Conclusion
    score = risk.get("score", 55)
    if score <= 25: stance = "Looks safe at a glance."
    elif score <= 60: stance = "Reasonable but verify key details."
    else: stance = "High risk — avoid until verified."
    conclusion = f"Current risk score is {score} (0 safer → 100 riskier). {stance} The score increases for missing seller details, unrealistic pricing, or contradictory claims; it decreases for realistic prices and concrete specifics (mileage/VIN/IMEI/receipt)."

    return {"summary": summary, "p1": p1, "p2": p2, "p3": p3, "conclusion": conclusion}

def _render_html_report(p: Dict[str, Any]) -> str:
    s = (p.get("struct") or {})
    f = (s.get("fields") or {})
    risk = p.get("risk") or {}
    meta = (p.get("meta") or {})
    market = (meta.get("market") or {})
    report_txt = _build_ai_report_text(p)

    def esc(x): return html.escape(str(x)) if x is not None else "—"
    rows = []
    def row(k,v): rows.append(f"<tr><th>{esc(k)}</th><td>{esc(v) if v not in (None,'') else '—'}</td></tr>")

    row("Category", s.get("category"))
    row("Make", f.get("make"))
    row("Model", f.get("model"))
    row("Year", f.get("year"))
    if s.get("category") == "car":
        row("Mileage (km)", f.get("mileage_km"))
        row("Transmission", f.get("transmission"))
    row("Price", _fmt_money(s.get("price")) if s.get("price") is not None else "—")
    row("Currency", s.get("currency") or "ZAR")
    row("Location", s.get("location"))
    row("Seller handle", (s.get("seller") or {}).get("handle"))
    row("Seller phone", (s.get("seller") or {}).get("phone"))

    market_html = ""
    if market.get("ok"):
        srcs = market.get("sources") or []
        hosts = []
        for src in srcs[:6]:
            link = src.get("link","")
            try: host = link.split("/")[2].replace("www.","")
            except Exception: host = link
            hosts.append(esc(host))
        market_html = f"""
        <div class="market">
          <div class="stat">Avg: <b>{_fmt_money(market.get('avg'))}</b></div>
          <div class="stat">Min: <b>{_fmt_money(market.get('min'))}</b></div>
          <div class="stat">Max: <b>{_fmt_money(market.get('max'))}</b></div>
          <div class="stat">Samples: <b>{esc(market.get('count'))}</b></div>
        </div>
        <div class="srcs">Sources: {(' • '.join(hosts)) if hosts else '—'}</div>
        """

    score = risk.get("score", 55)
    label = risk.get("label", "Review")

    return f"""<!doctype html><html><head>
<meta charset="utf-8"/><title>Report</title>
<style>
body{{font:14px/1.5 -apple-system,Segoe UI,Inter,Roboto,Arial;color:#eaf2fa;background:#0b0d10;margin:0}}
.wrap{{max-width:900px;margin:24px auto;padding:0 16px}}
.card{{background:#10151c;border:1px solid #1a2430;border-radius:14px;padding:16px}}
h1{{font-size:18px;margin:0 0 10px}}
h2{{font-size:15px;margin:14px 0 8px}}
table{{width:100%;border-collapse:separate;border-spacing:0}}
th,td{{text-align:left;padding:8px 10px;border-top:1px solid #16202b}}
th{{width:160px;color:#c7d6e8}}
.market{{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0}}
.stat{{padding:6px 10px;border:1px solid #223243;border-radius:10px;background:#0f1821}}
.srcs{{color:#9bb2c9;font-size:12px}}
.badge{{display:inline-block;padding:4px 8px;border:1px solid #223243;border-radius:999px;background:#0e161f}}
p{{margin:.4rem 0;color:#dfeaf6}}
.small{{color:#9bb2c9;font-size:12px}}
</style></head><body>
<div class="wrap">
  <div class="card">
    <h1>AI Report</h1>
    <div class="badge">Risk: {esc(label)} • score {esc(score)}</div>
    {market_html}
    <h2>Summary</h2>
    <p>{esc(report_txt['summary'])}</p>
    <h2>Detailed analysis</h2>
    <p>{esc(report_txt['p1'])}</p>
    <p>{esc(report_txt['p2'])}</p>
    <p>{esc(report_txt['p3'])}</p>
    <h2>Conclusion</h2>
    <p>{esc(report_txt['conclusion'])}</p>
    <h2>Extracted details</h2>
    <table>{"".join(rows)}</table>
    <p class="small" style="margin-top:12px">Generated by Mzansi Market Guardian.</p>
  </div>
</div>
</body></html>"""

@router.post("/verify")
async def verify(
    request: Request,
    text: Optional[str] = Form(None),
    image: Optional[UploadFile] = File(None)
):
    debug = request.query_params.get("debug", "").lower() in ("1","true","yes","y")
    processed_text = text.strip() if text and text.strip() else None

    image_bytes = None
    if image and getattr(image, "size", 0) > 0:
        try:
            content = await image.read()
            if content:
                image_bytes = content
                if debug:
                    logger.info(f"Received image: {image.filename}, size: {len(content)} bytes")
        except Exception as e:
            logger.error(f"Failed to read uploaded image: {e}")
            image_bytes = None

    if debug:
        logger.info(f"Processing - text: {bool(processed_text)}, image: {bool(image_bytes)}")

    state_in = {"text": processed_text, "image_bytes": image_bytes, "debug": debug}
    try:
        out = graph.invoke(state_in)
        payload = {
            "combined_text": out.get("combined_text", ""),
            "raw_excerpt": out.get("raw_excerpt"),
            "struct": _clean_for_json(out.get("struct")),
            "risk": _clean_for_json(out.get("risk")),
            "report": _clean_for_json(out.get("report")),
            "meta": _clean_for_json(out.get("meta")),  # includes market + price_checks
            "debug": debug,
        }
        rid = _save_report(payload)
        if isinstance(payload.get("report"), dict):
            payload["report"]["url"] = f"/report/{rid}"
            payload["report"]["pdf_url"] = f"/report/{rid}?download=1"
        else:
            payload["report"] = {"url": f"/report/{rid}", "pdf_url": f"/report/{rid}?download=1"}

        if debug:
            payload["__debug_ingestion__"] = _clean_for_json(out.get("__debug_ingestion__", {}))
        return JSONResponse(payload)
    except Exception as e:
        logger.exception(f"Graph execution failed: {e}")
        return JSONResponse({"error": "Processing failed", "debug": debug}, status_code=500)

@router.get("/report/{rid}")
async def get_report(rid: str, download: Optional[str] = None):
    p = _load_report(rid)
    if not p:
        return JSONResponse({"detail":"Not Found"}, status_code=404)
    html_doc = _render_html_report(p)
    if download:
        return Response(content=html_doc, media_type="text/html",
                        headers={"Content-Disposition": f'attachment; filename=\"report-{rid}.html\"'})
    return HTMLResponse(html_doc)