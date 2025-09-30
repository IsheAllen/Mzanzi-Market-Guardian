# tools/scrape.py
import re
import time
import math
import random
import html
from typing import List, Dict, Optional, Tuple
from urllib.parse import urlencode, urlparse

import requests
from bs4 import BeautifulSoup

# --- Configuration ---

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0 Safari/537.36"
)

REQUEST_TIMEOUT = 10  # seconds
REQUEST_SLEEP_RANGE = (0.6, 1.2)  # polite delay between requests

# Trust lists per category (add/remove as you like)
TRUSTED_DOMAINS = {
    "car": [
        "autotrader.co.za",
        "cars.co.za",
        "gumtree.co.za",      # mixed quality; keep last
        "olx.co.za",          # mixed quality; keep last
    ],
    "phone": [
        "istore.co.za",
        "takealot.com",
        "incredible.co.za",
        "makro.co.za",
        "game.co.za",
        "hi-online.co.za",
        "vodacom.co.za",
        "mtn.co.za",
        "cellc.co.za",
        "amazon.com",         # fallback global
    ],
    "laptop": [
        "takealot.com",
        "incredible.co.za",
        "evetech.co.za",
        "makro.co.za",
        "game.co.za",
        "dionwired.co.za",
        "matrixwarehouse.co.za",
        "amazon.com",
    ],
    "general": [
        "takealot.com",
        "makro.co.za",
        "game.co.za",
        "hi-online.co.za",
        "amazon.com",
    ],
}

# --- Helpers ---

_price_re = re.compile(
    r"(?:^|\b|[\s,>])(?:R\s*[\d\s,]+(?:\.\d{2})?)",
    re.IGNORECASE,
)

def _clean_spaces(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()

def _price_to_float_zar(text: str) -> Optional[float]:
    """
    Accepts a substring like 'R 469 000' or 'R469,000.00'
    Returns float (ZAR) or None if no ZAR marker.
    """
    if "R" not in text and "r" not in text:
        return None
    # pull digits and separators after the R
    m = re.search(r"R\s*([\d\s,]+(?:\.\d{2})?)", text, flags=re.IGNORECASE)
    if not m:
        return None
    val = m.group(1)
    # remove spaces/commas, handle decimal
    val = val.replace(" ", "").replace(",", "")
    try:
        return float(val)
    except Exception:
        return None

def _headers() -> Dict[str, str]:
    return {"User-Agent": USER_AGENT, "Accept-Language": "en-ZA,en;q=0.8"}

def _get(url: str) -> Optional[str]:
    try:
        r = requests.get(url, headers=_headers(), timeout=REQUEST_TIMEOUT)
        if r.status_code in (200, 203):
            return r.text
        return None
    except Exception:
        return None

def _sleep():
    time.sleep(random.uniform(*REQUEST_SLEEP_RANGE))

def _domain(url: str) -> str:
    try:
        return urlparse(url).netloc.lower()
    except Exception:
        return ""

# --- Search (DuckDuckGo HTML) ---

def duckduckgo_search(query: str, domains: Optional[List[str]] = None, max_results: int = 6) -> List[str]:
    """
    Uses DuckDuckGo's HTML endpoint (no key).
    Optionally boosts by appending 'site:domain1 OR site:domain2 ...'
    """
    site_clause = ""
    if domains:
        site_clause = " " + " OR ".join([f"site:{d}" for d in domains])

    q = f"{query}{site_clause}"
    url = "https://html.duckduckgo.com/html/?" + urlencode({"q": q})
    html_text = _get(url)
    if not html_text:
        return []

    soup = BeautifulSoup(html_text, "lxml")
    urls: List[str] = []
    for a in soup.select("a.result__a"):
        href = a.get("href")
        if not href:
            continue
        # ddg wraps redirects sometimes, but href is usually the final target
        urls.append(href)
        if len(urls) >= max_results:
            break

    # filter by trusted domains if provided
    if domains:
        urls = [u for u in urls if any(d in _domain(u) for d in domains)]

    return urls

# --- Price extraction from retailer pages ---

def extract_prices_from_html(html_text: str) -> List[float]:
    prices: List[float] = []
    for m in _price_re.finditer(html_text):
        snippet = m.group(0)
        val = _price_to_float_zar(snippet)
        if val is not None:
            prices.append(val)
    return prices

def fetch_prices_from_urls(urls: List[str], max_pages: int = 5) -> List[Tuple[str, float]]:
    samples: List[Tuple[str, float]] = []
    for i, u in enumerate(urls[:max_pages]):
        _sleep()
        text = _get(u)
        if not text:
            continue
        # sometimes content is encoded; normalize
        text = html.unescape(text)
        found = extract_prices_from_html(text)
        # keep a sane range to avoid capturing random page furniture (e.g., 1.00, R 5)
        found = [p for p in found if p >= 500 and p <= 5_000_000]
        if not found:
            continue
        # pick the most "prominent" price (median)
        found.sort()
        price = found[len(found)//2]
        samples.append((u, price))
    return samples

# --- Market comparison ---

def market_compare(struct: Dict, combined_text: Optional[str] = None) -> Dict:
    """
    Given extracted struct, run a quick market comparison.
    Returns:
    {
      "ok": bool,
      "query": "...",
      "avg_price_zar": float|None,
      "median_price_zar": float|None,
      "count": int,
      "samples": [{"url":..., "price_zar":...}, ...]
    }
    """
    if not struct:
        return {"ok": False, "reason": "no struct"}
    cat = (struct.get("category") or "general").lower()
    fields = struct.get("fields") or {}
    make = (fields.get("make") or "").strip()
    model = (fields.get("model") or "").strip()
    year = fields.get("year")
    # price from listing
    listing_price = struct.get("price")

    if make and model and year:
        q = f"{year} {make} {model}"
    elif make and model:
        q = f"{make} {model}"
    else:
        # fallback to combined text
        q = (combined_text or "").strip()
        if not q:
            # final fallback
            q = "best price in south africa"

    domains = TRUSTED_DOMAINS.get(cat, TRUSTED_DOMAINS["general"])
    urls = duckduckgo_search(q, domains=domains, max_results=6)
    if not urls:
        return {"ok": False, "query": q, "reason": "no search results"}

    samples = fetch_prices_from_urls(urls, max_pages=5)
    if not samples:
        return {"ok": False, "query": q, "reason": "no prices found", "urls": urls}

    prices = [p for _, p in samples]
    prices.sort()
    median = prices[len(prices)//2]
    avg = sum(prices) / len(prices) if prices else None

    out = {
        "ok": True,
        "query": q,
        "avg_price_zar": avg,
        "median_price_zar": median,
        "count": len(prices),
        "samples": [{"url": u, "price_zar": p} for u, p in samples],
        "listing_price_zar": listing_price,
        "trusted_domains": domains,
    }
    return out