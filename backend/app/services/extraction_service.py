import os
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Dict, Any, Optional, List
from sqlalchemy.orm import Session
from app.models.models import ExpenseClaim, ExtractedReceiptData, ExpenseLineItem
from app.services.ocr_service import extract_raw_text, pdf_first_page_to_image
from app.services.groq_service import extract_with_groq_text, extract_with_groq_vision
from app.services.duplicate_service import normalize_vendor


def _safe_date(val: Any) -> Optional[date]:
    if not val or not isinstance(val, str):
        return None
    try:
        return date.fromisoformat(val.strip()[:10])
    except Exception:
        return None


def _safe_decimal(val: Any) -> Optional[Decimal]:
    if val is None or val == "":
        return None
    try:
        return Decimal(str(val)).quantize(Decimal("0.01"))
    except Exception:
        return None


def run_extraction_pipeline(db: Session, claim: ExpenseClaim, file_path: str, content_type: str) -> ExtractedReceiptData:
    warnings: List[str] = []
    raw_text, ocr_warnings = extract_raw_text(file_path, content_type)
    warnings.extend(ocr_warnings)

    parsed: Optional[Dict[str, Any]] = None
    method = "manual"

    is_pdf = Path(file_path).suffix.lower() == ".pdf" or content_type == "application/pdf"

    # Strategy 1: If we have rich OCR / PDF text, try Groq text model first
    if raw_text and len(raw_text.strip()) >= 15:
        parsed, groq_w = extract_with_groq_text(raw_text)
        warnings.extend(groq_w)
        if parsed:
            method = "ocr_groq_text"

    # Strategy 2: If no parsed result yet, try Groq Vision on image (or rendered first page of PDF)
    if not parsed:
        vision_path = file_path
        temp_img = None
        if is_pdf:
            temp_img = f"{file_path}.page1.png"
            if pdf_first_page_to_image(file_path, temp_img):
                vision_path = temp_img
            else:
                vision_path = None
        if vision_path and os.path.exists(vision_path):
            parsed, vis_w = extract_with_groq_vision(vision_path)
            warnings.extend(vis_w)
            if parsed:
                method = "groq_vision"
        if temp_img and os.path.exists(temp_img):
            try:
                os.remove(temp_img)
            except Exception:
                pass

    if not parsed:
        method = "ocr_only" if raw_text else "manual"
        warnings.append("Automatic extraction could not populate structured fields. Please review and enter details manually.")

    # Persist ExtractedReceiptData
    extracted = db.query(ExtractedReceiptData).filter(ExtractedReceiptData.claim_id == claim.id).first()
    if not extracted:
        extracted = ExtractedReceiptData(claim_id=claim.id)
        db.add(extracted)

    extracted.raw_ocr_text = raw_text
    extracted.extraction_method = method
    extracted.detected_language = (parsed or {}).get("detected_language")
    extracted.raw_json = parsed
    extracted.confidence_scores = (parsed or {}).get("confidence")
    extracted.missing_fields = (parsed or {}).get("missing_fields", [])
    extracted.extraction_warnings = warnings

    # Populate claim fields ONLY when extracted (never fabricate)
    if parsed:
        claim.vendor_name = parsed.get("vendor_name") or claim.vendor_name
        claim.normalized_vendor = normalize_vendor(claim.vendor_name)
        claim.vendor_address = parsed.get("vendor_address") or claim.vendor_address
        claim.bill_number = parsed.get("bill_number") or claim.bill_number
        ed = _safe_date(parsed.get("expense_date"))
        if ed:
            claim.expense_date = ed
        claim.expense_time = parsed.get("expense_time") or claim.expense_time
        claim.category = parsed.get("category") or claim.category
        claim.subcategory = parsed.get("subcategory") or claim.subcategory
        claim.city = parsed.get("city") or claim.city
        claim.subtotal = _safe_decimal(parsed.get("subtotal"))
        claim.gst_amount = _safe_decimal(parsed.get("gst_amount"))
        claim.gst_percentage = _safe_decimal(parsed.get("gst_percentage"))
        claim.total_amount = _safe_decimal(parsed.get("total_amount"))
        claim.currency = parsed.get("currency") or "INR"
        claim.payment_method = parsed.get("payment_method") or claim.payment_method
        claim.hotel_check_in = _safe_date(parsed.get("hotel_check_in"))
        claim.hotel_check_out = _safe_date(parsed.get("hotel_check_out"))
        if parsed.get("num_nights") is not None:
            try:
                claim.num_nights = int(parsed.get("num_nights"))
            except Exception:
                pass
        claim.includes_breakfast = bool(parsed.get("includes_breakfast", False))
        claim.hotel_has_company_gstin = bool(parsed.get("hotel_has_company_gstin", False))
        claim.hotel_has_employee_name = bool(parsed.get("hotel_has_employee_name", False))
        claim.employee_name_on_receipt = parsed.get("employee_name_on_receipt")
        claim.meal_type = parsed.get("meal_type") or claim.meal_type
        if parsed.get("attendee_count") is not None:
            try:
                claim.attendee_count = int(parsed.get("attendee_count"))
            except Exception:
                pass
        claim.travel_class = parsed.get("travel_class") or claim.travel_class
        claim.prior_approval_ref = parsed.get("prior_approval_ref") or claim.prior_approval_ref
        claim.amount_in_words_mismatch = bool(parsed.get("amount_in_words_mismatch", False))

        # Line items
        items = parsed.get("line_items") or []
        if items:
            db.query(ExpenseLineItem).filter(ExpenseLineItem.claim_id == claim.id).delete()
            for item in items:
                amt = _safe_decimal(item.get("amount")) or Decimal("0.00")
                qty = _safe_decimal(item.get("quantity")) or Decimal("1.00")
                db.add(ExpenseLineItem(
                    claim_id=claim.id,
                    name=str(item.get("name") or "Item"),
                    quantity=qty,
                    unit_price=_safe_decimal(item.get("unit_price")),
                    amount=amt,
                    category=item.get("category") or claim.category,
                    is_non_reimbursable=bool(item.get("is_non_reimbursable", False)),
                    non_reimbursable_reason=item.get("non_reimbursable_reason"),
                ))

    db.flush()
    return extracted
