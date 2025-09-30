# tools/web_fetch.py
from typing import Optional
import httpx
from bs4 import BeautifulSoup

DEFAULT_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

def fetch_and_clean(url: str, timeout: float = 8.0) -> Optional[str]:
    """
    Fetch URL and return simplified visible text.
    Returns None on any network/parse failure.
    """
    try:
        headers = {"User-Agent": DEFAULT_UA}
        with httpx.Client(headers=headers, timeout=timeout, follow_redirects=True) as client:
            resp = client.get(url)
            if resp.status_code >= 400:
                return None
            html = resp.text
    except Exception:
        return None

    try:
        soup = BeautifulSoup(html, "html.parser")

        # Remove script/style/noscript
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()

        # Try common clutter
        for sel in ["header", "footer", "nav", "form", "aside"]:
            for node in soup.select(sel):
                node.decompose()

        # Get text
        text = soup.get_text(separator="\n")
        # Normalize whitespace
        lines = [ln.strip() for ln in text.splitlines()]
        lines = [ln for ln in lines if ln]
        cleaned = "\n".join(lines)

        # Basic guard: return something only if it looks non-empty
        return cleaned if cleaned and len(cleaned) > 40 else None
    except Exception:
        return None