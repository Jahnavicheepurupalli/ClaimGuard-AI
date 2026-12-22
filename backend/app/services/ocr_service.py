import os
from pathlib import Path
from typing import Tuple, List
from PIL import Image

try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None

try:
    import pytesseract
except ImportError:
    pytesseract = None


def extract_text_from_pdf(file_path: str) -> Tuple[str, List[str]]:
    warnings: List[str] = []
    if fitz is None:
        return "", ["PyMuPDF is not installed; cannot extract PDF text."]
    try:
        doc = fitz.open(file_path)
        texts = []
        for page in doc:
            texts.append(page.get_text("text"))
        doc.close()
        full_text = "\n".join(texts).strip()
        if not full_text:
            warnings.append("PDF appears to contain scanned images with no selectable text.")
        return full_text, warnings
    except Exception as e:
        return "", [f"Failed to read PDF: {str(e)}"]


def pdf_first_page_to_image(file_path: str, out_path: str) -> bool:
    if fitz is None:
        return False
    try:
        doc = fitz.open(file_path)
        if len(doc) == 0:
            doc.close()
            return False
        page = doc[0]
        pix = page.get_pixmap(dpi=150)
        pix.save(out_path)
        doc.close()
        return True
    except Exception:
        return False


def extract_text_from_image(file_path: str) -> Tuple[str, List[str]]:
    warnings: List[str] = []
    if pytesseract is None:
        return "", ["pytesseract not installed; skipping local OCR."]
    try:
        img = Image.open(file_path)
        # Convert to grayscale for better OCR contrast
        gray = img.convert("L")
        # Try multilingual (English + Hindi + Telugu), fall back to English
        try:
            text = pytesseract.image_to_string(gray, lang="eng+hin+tel")
        except Exception:
            text = pytesseract.image_to_string(gray)
        return (text or "").strip(), warnings
    except Exception as e:
        return "", [f"OCR unavailable or failed: {str(e)}"]


def extract_raw_text(file_path: str, content_type: str) -> Tuple[str, List[str]]:
    ext = Path(file_path).suffix.lower()
    if ext == ".pdf" or content_type == "application/pdf":
        return extract_text_from_pdf(file_path)
    return extract_text_from_image(file_path)
