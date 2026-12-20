"""Extract editable suggestions from a certificate image. No registry decisions here."""
import re
from io import BytesIO

import pytesseract
from fastapi import HTTPException
from PIL import Image, ImageOps, UnidentifiedImageError

from app.config import settings

pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD
MAX_PIXELS = 20_000_000


def extract_text(content: bytes, expected_format: str) -> str:
    """Validate an image and read its English text with local Tesseract."""
    try:
        with Image.open(BytesIO(content), formats=["JPEG", "PNG"]) as image:
            if image.format != expected_format:
                raise HTTPException(415, "The file type and image content do not match.")
            # A small compressed file can decode to a very large image.
            if image.width * image.height > MAX_PIXELS:
                raise HTTPException(413, "Use an image of 20 megapixels or less.")
            image.verify()
        # Pillow requires reopening after verify(). Decode before starting Tesseract.
        with Image.open(BytesIO(content), formats=["JPEG", "PNG"]) as image:
            # Correct camera rotation before enhancing grayscale contrast.
            gray = ImageOps.exif_transpose(image).convert("L")
            prepared = ImageOps.autocontrast(gray)
    except Image.DecompressionBombError:
        raise HTTPException(413, "Image dimensions are too large.") from None
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        raise HTTPException(415, "Upload a valid JPG, JPEG or PNG image.") from None

    try:
        # Limit time on difficult scans so users can switch to manual entry.
        text = pytesseract.image_to_string(prepared, lang="eng", timeout=20)
    except (RuntimeError, OSError):
        raise HTTPException(503, "OCR is unavailable. Try manual verification.") from None
    if not any(char.isalnum() for char in text):
        raise HTTPException(422, "No readable text found. Try a clearer image or enter details manually.")
    return text


def parse_certificate_fields(text: str) -> dict:
    """Labels differ between issuers. Leave missing values empty for user review."""
    fields = {"certificate_number": "", "student_name": "", "institution_name": ""}
    for raw_line in text.splitlines():
        line = " ".join(raw_line.split())
        # Preserve internal separators in numbers like AB/2024/B.TECH/7.
        number = re.search(
            r"\b(?:certificate|cert\.?|registration|reg\.?|sr\.?)\s*(?:number|no\.?|id|#)\s*[:#-]?\s*([A-Z0-9][A-Z0-9./_-]*)",
            line, re.IGNORECASE,
        )
        if number and not fields["certificate_number"]:
            fields["certificate_number"] = number.group(1).rstrip(".").upper()
        name = re.match(
            r"(?:(?:student(?:'s)?|candidate)\s+name|name(?: of (?:the )?student)?|(?:this is to )?certify that)(?:\s*[:.-]\s*|\s+)(.+)",
            line, re.IGNORECASE,
        )
        if name and not fields["student_name"]:
            # Stop before common prose or roll number labels on the same line.
            fields["student_name"] = re.split(r"\s+(?:has|roll|s/o|d/o)\b", name.group(1), flags=re.I)[0]
        issuer = re.match(r"(?:institution(?: name)?|university|college|issued by)\s*[:-]\s*(.+)", line, re.I)
        # Prefer a labeled issuer over a heading inferred from keywords.
        if issuer:
            fields["institution_name"] = issuer.group(1)
        elif not fields["institution_name"] and re.search(r"\b(university|college|institute|polytechnic)\b", line, re.I):
            fields["institution_name"] = line
    return fields
