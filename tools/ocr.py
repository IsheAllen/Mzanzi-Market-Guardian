# tools/ocr.py
from typing import Optional
from PIL import Image, ImageOps, ImageFilter
import io
import pytesseract

def _preprocess(img: Image.Image) -> Image.Image:
    # 2x upscale + grayscale + contrast + unsharp helps price strings like "R 329 990"
    w, h = img.size
    img = img.convert("L")  # grayscale
    img = img.resize((int(w * 2), int(h * 2)), Image.LANCZOS)
    img = ImageOps.autocontrast(img, cutoff=2)
    img = img.filter(ImageFilter.UnsharpMask(radius=1.2, percent=150, threshold=2))
    return img

def ocr_image_to_text(image_bytes: bytes, lang: str = "eng") -> str:
    try:
        img = Image.open(io.BytesIO(image_bytes))
    except Exception:
        return ""

    img = _preprocess(img)

    # PSM 6 (single uniform block), OEM 3 (LSTM only), preserve punctuation/spaces
    config = "--psm 6 --oem 3"
    text = pytesseract.image_to_string(img, lang=lang, config=config)

    # Normalize newlines & common OCR quirks
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Collapse excessive spaces but keep spaces between digits for price regex to reassemble
    lines = [ " ".join(l.split()) for l in text.split("\n") ]
    return "\n".join(l for l in lines if l)