# agents/search.py
from __future__ import annotations
import os, re, math, json, logging
from typing import List, Dict, Any, Optional, Tuple, Union
from urllib.parse import urlencode
import requests

# Load .env here too (so uvicorn workers get the keys)
try:
    from dotenv import load_dotenv  # type: ignore
    load_dotenv()
except Exception:
    pass

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
GOOGLE_CSE_ID  = os.getenv("GOOGLE_CSE_ID")
DEFAULT_NUM_RESULTS = int(os.getenv("CSE_NUM_RESULTS", "8"))
REQUEST_TIMEOUT = float(os.getenv("CSE_TIMEOUT_SECONDS", "8.0"))
DEFAULT_GL = os.getenv("CSE_GL", "za")

PRICE_RX = re.compile(r"(?ix)\bR\s*(?:\d{1,3}(?:[ ,]\d{3})+|\d+)(?:[.,]\d{2})?\b")
MAX_TEXT_LEN = 800

STOP = {"product","code","sale","ends","delivery","add","cart","compare","wishlist","stock",
        "collection","points","area","reviews","ratings","warranty","insights","available",
        "automatic","manual","used","new","price","from","deal","today"}

BRANDS = ["Apple","Samsung","Huawei","Xiaomi","Nokia","Tecno","Infinix","Sony","LG","Lenovo",
          "HP","Dell","Acer","Asus","MSI","Smeg","Hisense","Defy","Bosch","Kenwood","Philips",
          "BMW","Toyota","Volkswagen","VW","Audi","Ford","Hyundai","Kia","Suzuki","Nissan","Mazda","Honda"]

def _to_float_rand(s: str) -> Optional[float]:
    if not s: return None
    s = s.strip()
    if s[:1].upper() == "R": s = s[1:].strip()
    s = s.replace(" ", "")
    if "," in s and "." in s: s = s.replace(",", "")
    elif "," in s: s = s.replace(",", ".") if s.count(",")==1 else s.replace(",", "")
    try: return float(s)
    except: return None

def _extract_prices_from_text(text: str) -> List[float]:
    if not text: return []
    vals = []
    for m in PRICE_RX.finditer(text[:MAX_TEXT_LEN]):
        v = _to_float_rand(m.group(0))
        if v is not None: vals.append(v)
    return vals

def _google_cse(query: str, num: int, gl: str) -> Dict[str, Any]:
    if not GOOGLE_API_KEY or not GOOGLE_CSE_ID:
        raise RuntimeError("Missing GOOGLE_API_KEY or GOOGLE_CSE_ID in environment.")
    params = {"key": GOOGLE_API_KEY, "cx": GOOGLE_CSE_ID, "q": query, "num": max(1,min(10,num)), "gl": gl, "safe":"off"}
    url = "https://www.googleapis.com/customsearch/v1?" + urlencode(params)
    logger.info(f"[market] GET {url}")
    resp = requests.get(url, timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()
    return resp.json()

def _trim_outliers(vals: List[float], lo_q=0.1, hi_q=0.9) -> List[float]:
    if len(vals) <= 3: return vals
    s = sorted(vals)
    lo = max(0, int(math.floor(lo_q * (len(s)-1))))
    hi = min(len(s)-1, int(math.ceil(hi_q * (len(s)-1))))
    return s[lo:hi+1]

def _collect_prices(items: List[Dict[str, Any]]) -> Tuple[List[float], List[Dict[str, Any]]]:
    prices, sources = [], []
    for it in items or []:
        title = (it.get("title") or "")[:MAX_TEXT_LEN]
        snippet = (it.get("snippet") or "")[:MAX_TEXT_LEN]
        link = it.get("link") or ""
        vals = _extract_prices_from_text(title) + _extract_prices_from_text(snippet)
        if not vals: continue
        best = max(vals)
        prices.append(best)
        sources.append({"title": title[:120], "link": link, "price": best, "currency":"ZAR", "from":"cse"})
    return prices, sources

def _build_query(struct: Dict[str, Any]) -> Optional[str]:
    fields = (struct or {}).get("fields") or {}
    make  = (fields.get("make") or "").strip()
    model = (fields.get("model") or "").strip()
    year  = (fields.get("year") or "")
    cat   = (struct or {}).get("category") or ""
    cat_kw = ""
    if str(cat).lower() == "phone":    cat_kw = " smartphone"
    elif str(cat).lower() == "laptop": cat_kw = " laptop"
    elif str(cat).lower() == "appliance":
        if "toaster" not in model.lower(): cat_kw = " toaster"
    base = " ".join(x for x in [str(year).strip() if year else "", make, model] if x)
    if base: return f"{base}{cat_kw} price South Africa".strip()
    return None

def _fallback_query_from_text(text: str, struct: Dict[str,Any]) -> Optional[str]:
    if not text: return None
    t = re.sub(r"\s+", " ", text).strip()
    cat = (struct or {}).get("category","").lower()
    if cat == "appliance" and ("smeg" in t.lower() and "toaster" in t.lower()):
        m = re.search(r"([A-Z]{2,}\d+[A-Z0-9]{0,})", t)
        code = m.group(1) if m else ""
        phrase = "Smeg " + ("Toaster " + code if code else "Toaster")
        return f"{phrase} price South Africa"
    for b in BRANDS:
        i = t.lower().find(b.lower()+" ")
        if i >= 0:
            frag = t[i:i+140]
            tokens = frag.split()
            kept = []
            for w in tokens:
                lw = w.lower().strip(",.|:;-/()[]")
                if lw in STOP: break
                kept.append(w)
                if len(kept) >= 10: break
            phrase = " ".join(kept)
            if phrase:
                tail = ""
                if cat == "phone": tail = " smartphone"
                elif cat == "laptop": tail = " laptop"
                return f"{phrase}{tail} price South Africa"
    return " ".join(t.split()[:6]) + " price South Africa"

def estimate_market(struct: Dict[str, Any], fallback_query: Optional[str] = None) -> Dict[str, Any]:
    query = _build_query(struct) or fallback_query
    if not query:
        return {"ok": False, "reason":"no_query", "query": None, "avg": None, "min": None, "max": None, "count": 0, "currency":"ZAR", "sources":[]}
    try:
        data = _google_cse(query, num=DEFAULT_NUM_RESULTS, gl=DEFAULT_GL)
        items = data.get("items") or []
        raw_prices, srcs = _collect_prices(items)
        if not raw_prices:
            return {"ok": False, "reason":"no_prices_found", "query": query, "avg": None, "min": None, "max": None, "count": 0, "currency":"ZAR", "sources":[]}
        kept = _trim_outliers(raw_prices) or raw_prices
        avg = sum(kept)/len(kept); mn=min(kept); mx=max(kept)
        filtered_srcs = [s for s in srcs if s.get("price") is not None and mn <= s["price"] <= mx]
        return {"ok": True, "query": query, "avg": round(avg,2), "min": round(mn,2), "max": round(mx,2), "count": len(kept), "currency": "ZAR", "sources": filtered_srcs[:8]}
    except requests.HTTPError as e:
        logger.exception("[market] CSE HTTP error")
        return {"ok": False, "reason": f"http_error:{getattr(e.response,'status_code','')}", "query": query, "avg": None, "min": None, "max": None, "count": 0, "currency": "ZAR", "sources": []}
    except Exception:
        logger.exception("[market] CSE unknown error")
        return {"ok": False, "reason": "unknown_error", "query": query, "avg": None, "min": None, "max": None, "count": 0, "currency": "ZAR", "sources": []}

def run(state: Union[Dict[str, Any], Any]) -> Dict[str, Any]:
    struct = None; text = None
    if isinstance(state, dict):
        struct = state.get("struct")
        text = (state.get("combined_text") or "")[:600]
    else:
        struct = getattr(state, "struct", None)
        text = (getattr(state, "combined_text", "") or "")[:600]
    struct = struct if isinstance(struct, dict) else getattr(struct, "model_dump", lambda: {})()
    fallback = _fallback_query_from_text(text, struct)
    market = estimate_market(struct, fallback_query=fallback)
    chips = []
    for s in (market.get("sources") or [])[:6]:
        try: host = s["link"].split("/")[2].replace("www.","")
        except Exception: host = s.get("link","")
        if s.get("price") is not None:
            chips.append({"source": host, "value": s["price"], "currency": "ZAR"})
    return {"meta": {"market": market, "price_checks": chips}}