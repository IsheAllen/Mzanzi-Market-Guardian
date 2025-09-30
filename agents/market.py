# agents/market.py
from __future__ import annotations
import os, re, json, time
from typing import List, Dict, Any, Optional
import urllib.parse
import urllib.request

PRICE_RX = re.compile(r"(?:R\s?|\bZAR\s?)?([0-9]{1,3}(?:[ \u00A0,][0-9]{3})*(?:\.[0-9]{2})?)")

def _parse_price_zar(s: str) -> Optional[float]:
    m = PRICE_RX.search(s)
    if not m:
        return None
    raw = m.group(1)
    # normalize "3 199,00" / "3,199.00" / "3199"
    n = raw.replace("\u00A0", " ").replace(" ", "").replace(",", "")
    try:
        return float(n)
    except:
        try:
            # if decimal comma case (rare in ZA): "3 199,00"
            n2 = raw.replace("\u00A0", " ").replace(" ", "").replace(".", "").replace(",", ".")
            return float(n2)
        except:
            return None

def _cse_request(q: str, cse: str, key: str) -> Dict[str, Any]:
    url = "https://www.googleapis.com/customsearch/v1?" + urllib.parse.urlencode({
        "key": key,
        "cx": cse,
        "q": q,
        "num": 5,
        "safe": "active",
        "gl": "za",
        "hl": "en",
    })
    with urllib.request.urlopen(url, timeout=8) as r:
        return json.loads(r.read().decode("utf-8"))

def search_market_prices(make: str | None, model: str | None) -> Dict[str, Any]:
    """Return {'average': float|None, 'samples': [{source, title, price}], 'query': str}"""
    key = os.getenv("GOOGLE_API_KEY")
    cx  = os.getenv("GOOGLE_CSE_ID")
    out = {"average": None, "samples": [], "query": "", "error": None}

    if not key or not cx or not (make and model):
        out["error"] = "missing_keys_or_query"
        return out

    q = f"{make} {model} price South Africa"
    out["query"] = q

    try:
        data = _cse_request(q, cx, key)
        prices: List[float] = []
        samples = []
        for item in (data.get("items") or []):
            title = item.get("title", "")
            snippet = item.get("snippet", "")
            link = item.get("link", "")
            text = f"{title} — {snippet}"
            p = _parse_price_zar(text)
            if p:
                prices.append(p)
                samples.append({"source": urllib.parse.urlparse(link).netloc, "title": title[:120], "value": p, "currency": "ZAR"})
        if prices:
            out["average"] = round(sum(prices) / len(prices), 2)
            out["samples"] = samples[:5]
        return out
    except Exception as e:
        out["error"] = str(e)
        return out