# agents/ingestion.py
from __future__ import annotations

import io
import os
import sys
import logging
from typing import Dict, Any, Optional, Union
from PIL import Image, ImageOps, ImageFilter
import pytesseract
import shutil

try:
    from dotenv import load_dotenv  # type: ignore
    load_dotenv()
except Exception:
    pass

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
_handler = logging.StreamHandler(sys.stdout)
_handler.setFormatter(logging.Formatter("[ingestion] %(message)s"))
if not logger.handlers:
    logger.addHandler(_handler)


def _resolve_tesseract_cmd() -> Optional[str]:
    env_cmd = os.getenv("TESSERACT_CMD")
    if env_cmd and os.path.exists(env_cmd):
        logger.info(f"Using TESSERACT_CMD from env: {env_cmd}")
        return env_cmd

    for path in ("/opt/homebrew/bin/tesseract", "/usr/local/bin/tesseract", "/usr/bin/tesseract"):
        if os.path.exists(path):
            logger.info(f"Found tesseract at: {path}")
            return path

    which = shutil.which("tesseract")
    if which:
        logger.info(f"Found tesseract via PATH: {which}")
        return which

    logger.error("Tesseract not found in any common locations")
    return None


OCR_ENABLED = os.getenv("OCR_ENABLED", "true").lower() in ("1", "true", "yes", "y")
TESS_CMD = _resolve_tesseract_cmd()
if TESS_CMD:
    pytesseract.pytesseract.tesseract_cmd = TESS_CMD
    logger.info(f"Tesseract configured: {TESS_CMD}")
else:
    logger.warning("Tesseract not available - OCR will be disabled")


def _preprocess_for_ocr(image: Image.Image) -> Image.Image:
    img = image.convert("L")
    img = ImageOps.autocontrast(img, cutoff=2)
    img = img.filter(ImageFilter.SHARPEN)
    w, h = img.size
    # upscale small crops
    if max(w, h) < 800:
        scale = 800 / max(w, h)
        img = img.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)
    return img


def _ocr_image_bytes(image_bytes: bytes, debug: bool = False) -> str:
    if not OCR_ENABLED or not TESS_CMD:
        return ""

    try:
        logger.info(f"Starting OCR on {len(image_bytes)} bytes")
        with Image.open(io.BytesIO(image_bytes)) as im:
            logger.info(f"Image format: {im.format}, mode: {im.mode}, size: {im.size}")
            if im.mode not in ("L", "RGB"):
                im = im.convert("RGB")
            proc = _preprocess_for_ocr(im)

            # Pass 1: regular dense text
            cfg1 = "--oem 3 --psm 6"
            logger.info(f"OCR pass1 config: {cfg1}")
            t1 = (pytesseract.image_to_string(proc, lang="eng", config=cfg1) or "").strip()

            # Pass 2: sparse text mode (helps pick big isolated headers like the blue price)
            cfg2 = "--oem 3 --psm 11"
            logger.info(f"OCR pass2 config: {cfg2}")
            t2 = (pytesseract.image_to_string(proc, lang="eng", config=cfg2) or "").strip()

            # Merge (keep unique lines, preserve order preference of pass1)
            def _lines(s: str) -> list[str]:
                return [ln.strip() for ln in s.splitlines() if ln.strip()]

            seen: set[str] = set()
            merged_lines: list[str] = []
            for ln in _lines(t1) + _lines(t2):
                if ln not in seen:
                    seen.add(ln)
                    merged_lines.append(ln)

            text = "\n".join(merged_lines)
            if debug:
                prev = text[:200].replace("\n", " ")
                logger.info(f"OCR merged preview: '{prev}'")
            return text

    except Exception as e:
        logger.exception(f"OCR failed: {e}")
        return ""


def run(state: Union[Dict[str, Any], Any]) -> Dict[str, Any]:
    logger.info(f"Ingestion called with state type: {type(state)}")

    if isinstance(state, dict):
        text = state.get("text")
        image_bytes = state.get("image_bytes")
        debug = bool(state.get("debug", False))
    else:
        text = getattr(state, "text", None)
        image_bytes = getattr(state, "image_bytes", None)
        debug = bool(getattr(state, "debug", False))

    text_present = bool(isinstance(text, str) and text.strip())
    image_present = bool(image_bytes and isinstance(image_bytes, (bytes, bytearray)) and len(image_bytes) > 0)

    logger.info(f"text_present={text_present} preview={(text[:60] if text_present else None)}")
    logger.info(f"image_present={image_present} len={(len(image_bytes) if image_present else 0)}")
    logger.info(f"OCR_ENABLED={OCR_ENABLED} tesseract_cmd={TESS_CMD or 'NOT_FOUND'}")

    parts: list[str] = []
    if text_present:
        parts.append(text.strip())
    if image_present:
        parts.append(_ocr_image_bytes(image_bytes, debug=debug))

    combined = "\n".join([p for p in parts if p]).strip()

    return {
        "combined_text": combined,
        "raw_excerpt": combined[:280] if combined else None,
        "__debug_ingestion__": {
            "text_present": text_present,
            "image_present": image_present,
            "image_bytes_len": len(image_bytes) if image_present else 0,
            "tesseract_cmd": TESS_CMD,
            "tesseract_available": bool(TESS_CMD),
            "ocr_enabled": OCR_ENABLED,
            "combined_text_len": len(combined),
            "ocr_result_preview": combined[:100] if combined else None,
        },
    }