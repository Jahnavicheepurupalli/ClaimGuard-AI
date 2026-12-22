import os
import uuid
from datetime import datetime, date
from decimal import Decimal
from pathlib import Path
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from fastapi.responses import StreamingResponse, FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import desc, extract

from app.database.db import get_db
from app.config.settings import settings
from app.models.models import (
    Company, Employee, TripProject, CityTier, PolicyRule, PolicyVersion,
    ExpenseClaim, ReceiptFile, ExtractedReceiptData, ExpenseLineItem,
    AuditResult, Approval, ApprovalHistory,
)
from app.schemas.schemas import (
    ClaimUpdateIn, ManualClaimCreateIn, ApprovalActionIn, PolicyUpdateIn, PolicyCreateIn
)
from app.services.duplicate_service import compute_sha256, compute_average_hash, normalize_vendor
from app.services.extraction_service import run_extraction_pipeline
from app.services.policy_engine import audit_claim
from app.services.report_service import generate_csv_bytes, generate_pdf_bytes

router = APIRouter(prefix="/api")

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".pdf"}
MAX_FILE_SIZE_BYTES = 15 * 1024 * 1024  # 15 MB


def _float(val) -> Optional[float]:
    return float(val) if val is not None else None


def serialize_claim(claim: ExpenseClaim, include_details: bool = False) -> dict:
    data = {
        "id": claim.id,
        "claim_number": claim.claim_number,
        "employee_id": claim.employee_id,
        "employee_name": claim.employee.name if claim.employee else None,
        "department": claim.employee.department if claim.employee else None,
        "trip_project_code": claim.trip_project_code,
        "business_purpose": claim.business_purpose,
        "multilingual_notes": claim.multilingual_notes,
        "vendor_name": claim.vendor_name,
        "vendor_address": claim.vendor_address,
        "bill_number": claim.bill_number,
        "expense_date": claim.expense_date.isoformat() if claim.expense_date else None,
        "expense_time": claim.expense_time,
        "city": claim.city,
        "city_tier": claim.city_tier,
        "category": claim.category,
        "subcategory": claim.subcategory,
        "currency": claim.currency,
        "subtotal": _float(claim.subtotal),
        "gst_amount": _float(claim.gst_amount),
        "gst_percentage": _float(claim.gst_percentage),
        "total_amount": _float(claim.total_amount),
        "amount_in_words_mismatch": claim.amount_in_words_mismatch,
        "payment_method": claim.payment_method,
        "has_receipt": claim.has_receipt,
        "hotel_check_in": claim.hotel_check_in.isoformat() if claim.hotel_check_in else None,
        "hotel_check_out": claim.hotel_check_out.isoformat() if claim.hotel_check_out else None,
        "num_nights": claim.num_nights,
        "includes_breakfast": claim.includes_breakfast,
        "hotel_has_company_gstin": claim.hotel_has_company_gstin,
        "hotel_has_employee_name": claim.hotel_has_employee_name,
        "employee_name_on_receipt": claim.employee_name_on_receipt,
        "meal_type": claim.meal_type,
        "attendee_count": claim.attendee_count,
        "attendee_names": claim.attendee_names,
        "travel_class": claim.travel_class,
        "prior_approval_ref": claim.prior_approval_ref,
        "overall_audit_outcome": claim.overall_audit_outcome,
        "eligible_amount": _float(claim.eligible_amount) or 0.0,
        "excess_amount": _float(claim.excess_amount) or 0.0,
        "non_reimbursable_amount": _float(claim.non_reimbursable_amount) or 0.0,
        "is_duplicate": claim.is_duplicate,
        "duplicate_of_claim_id": claim.duplicate_of_claim_id,
        "duplicate_reason": claim.duplicate_reason,
        "requires_finance_head": claim.requires_finance_head,
        "is_confirmed": claim.is_confirmed,
        "approval_status": claim.approval_status,
        "submission_date": claim.submission_date.isoformat() if claim.submission_date else None,
        "created_at": claim.created_at.isoformat() if claim.created_at else None,
    }
    if include_details:
        data["receipt_files"] = [
            {
                "id": rf.id,
                "original_filename": rf.original_filename,
                "content_type": rf.content_type,
                "file_size": rf.file_size,
                "url": f"/api/files/{rf.id}",
            }
            for rf in claim.receipt_files
        ]
        if claim.extracted_data:
            ed = claim.extracted_data
            data["extracted_data"] = {
                "raw_ocr_text": ed.raw_ocr_text,
                "extraction_method": ed.extraction_method,
                "detected_language": ed.detected_language,
                "raw_json": ed.raw_json,
                "confidence_scores": ed.confidence_scores,
                "missing_fields": ed.missing_fields,
                "extraction_warnings": ed.extraction_warnings,
                "corrected_json": ed.corrected_json,
            }
        else:
            data["extracted_data"] = None
        data["line_items"] = [
            {
                "id": li.id,
                "name": li.name,
                "quantity": _float(li.quantity) or 1.0,
                "unit_price": _float(li.unit_price),
                "amount": _float(li.amount) or 0.0,
                "category": li.category,
                "is_non_reimbursable": li.is_non_reimbursable,
                "non_reimbursable_reason": li.non_reimbursable_reason,
                "audit_outcome": li.audit_outcome,
            }
            for li in claim.line_items
        ]
        data["audit_results"] = [
            {
                "id": ar.id,
                "policy_reference": ar.policy_reference,
                "status": ar.status,
                "reason": ar.reason,
                "claimed_amount": _float(ar.claimed_amount),
                "allowed_amount": _float(ar.allowed_amount),
                "excess_amount": _float(ar.excess_amount),
                "missing_information": ar.missing_information,
                "recommended_action": ar.recommended_action,
            }
            for ar in claim.audit_results
        ]
        data["approvals"] = [
            {
                "id": ap.id,
                "stage": ap.stage,
                "approver_id": ap.approver_id,
                "status": ap.status,
                "note": ap.note,
                "decided_at": ap.decided_at.isoformat() if ap.decided_at else None,
            }
            for ap in claim.approvals
        ]
        data["approval_history"] = [
            {
                "id": ah.id,
                "action": ah.action,
                "stage": ah.stage,
                "actor_name": ah.actor_name,
                "note": ah.note,
                "previous_status": ah.previous_status,
                "new_status": ah.new_status,
                "created_at": ah.created_at.isoformat() if ah.created_at else None,
            }
            for ah in sorted(claim.approval_history, key=lambda x: x.created_at or datetime.min, reverse=True)
        ]
    return data


def _gen_claim_number(db: Session) -> str:
    count = db.query(ExpenseClaim).count() + 1
    return f"CLM-{date.today().year}-{count:04d}"


# --- Health & Master Data ---
@router.get("/health")
def health():
    return {
        "status": "ok",
        "company": settings.COMPANY_NAME,
        "reference_date": settings.REFERENCE_DATE.isoformat(),
    }


@router.get("/company")
def get_company(db: Session = Depends(get_db)):
    comp = db.query(Company).first()
    if not comp:
        raise HTTPException(404, "Company not seeded")
    return {
        "name": comp.name,
        "gstin": comp.gstin,
        "head_office": comp.head_office,
        "currency": comp.currency,
        "reference_date": comp.reference_date.isoformat(),
    }


@router.get("/employees")
def list_employees(db: Session = Depends(get_db)):
    emps = db.query(Employee).order_by(Employee.employee_id).all()
    out = []
    for e in emps:
        claims = db.query(ExpenseClaim).filter(ExpenseClaim.employee_id == e.employee_id).all()
        total_claimed = sum((float(c.total_amount or 0) for c in claims if not c.is_duplicate), 0.0)
        out.append({
            "employee_id": e.employee_id,
            "name": e.name,
            "email": e.email,
            "department": e.department,
            "designation": e.designation,
            "base_city": e.base_city,
            "manager_id": e.manager_id,
            "claim_count": len(claims),
            "total_claimed": round(total_claimed, 2),
        })
    return out


@router.get("/trips")
def list_trips(db: Session = Depends(get_db)):
    trips = db.query(TripProject).order_by(TripProject.code).all()
    return [
        {
            "code": t.code,
            "ref_type": t.ref_type,
            "name": t.name,
            "city": t.city,
            "start_date": t.start_date.isoformat(),
            "end_date": t.end_date.isoformat(),
            "employee_id": t.employee_id,
        }
        for t in trips
    ]


@router.get("/city-tiers")
def list_city_tiers(db: Session = Depends(get_db)):
    tiers = db.query(CityTier).order_by(CityTier.tier, CityTier.city_name).all()
    return [{"id": c.id, "city_name": c.city_name, "tier": c.tier} for c in tiers]


# --- Dashboard ---
@router.get("/dashboard")
def get_dashboard(db: Session = Depends(get_db)):
    claims = db.query(ExpenseClaim).all()
    non_dup = [c for c in claims if not c.is_duplicate]

    total_claimed = sum(float(c.total_amount or 0) for c in non_dup)
    total_approved = sum(float(c.eligible_amount or 0) for c in non_dup if c.approval_status == "Approved")
    total_rejected = sum(float(c.total_amount or 0) for c in non_dup if c.approval_status == "Rejected")
    pending_review = sum(1 for c in claims if c.approval_status in ("Pending Review", "Manager Approved", "Pending Finance Head"))
    needs_info = sum(1 for c in claims if c.overall_audit_outcome == "Needs info" or c.approval_status == "Needs Info")
    duplicates = sum(1 for c in claims if c.is_duplicate)
    total_excess = sum(float(c.excess_amount or 0) for c in non_dup)

    # Category breakdown
    cat_map = {}
    for c in non_dup:
        cat = c.category or "Uncategorized"
        cat_map[cat] = cat_map.get(cat, 0.0) + float(c.total_amount or 0)
    category_data = [{"name": k, "amount": round(v, 2)} for k, v in sorted(cat_map.items(), key=lambda x: -x[1])]

    # Status distribution
    status_map = {}
    for c in claims:
        st = c.overall_audit_outcome or "Needs info"
        status_map[st] = status_map.get(st, 0) + 1
    status_data = [{"name": k, "count": v} for k, v in status_map.items()]

    # Top employees
    emp_map = {}
    for c in non_dup:
        name = c.employee.name if c.employee else c.employee_id
        key = (c.employee_id, name)
        emp_map[key] = emp_map.get(key, 0.0) + float(c.total_amount or 0)
    top_employees = [
        {"employee_id": k[0], "name": k[1], "amount": round(v, 2)}
        for k, v in sorted(emp_map.items(), key=lambda x: -x[1])[:8]
    ]

    # Monthly summary
    month_map = {}
    for c in non_dup:
        if c.expense_date:
            mkey = c.expense_date.strftime("%Y-%m")
        else:
            mkey = c.submission_date.strftime("%Y-%m") if c.submission_date else "Unknown"
        if mkey not in month_map:
            month_map[mkey] = {"month": mkey, "claimed": 0.0, "approved": 0.0}
        month_map[mkey]["claimed"] += float(c.total_amount or 0)
        if c.approval_status == "Approved":
            month_map[mkey]["approved"] += float(c.eligible_amount or 0)
    monthly_data = [
        {"month": v["month"], "claimed": round(v["claimed"], 2), "approved": round(v["approved"], 2)}
        for v in sorted(month_map.values(), key=lambda x: x["month"])
    ]

    return {
        "metrics": {
            "total_claims": len(claims),
            "total_claimed": round(total_claimed, 2),
            "total_approved": round(total_approved, 2),
            "total_rejected": round(total_rejected, 2),
            "pending_review": pending_review,
            "needs_info": needs_info,
            "possible_duplicates": duplicates,
            "total_over_limit": round(total_excess, 2),
        },
        "category_breakdown": category_data,
        "status_distribution": status_data,
        "top_employees": top_employees,
        "monthly_summary": monthly_data,
    }


# --- Upload & Claims ---
@router.post("/claims/upload")
async def upload_receipt(
    file: UploadFile = File(...),
    employee_id: str = Form(...),
    expense_date: Optional[str] = Form(None),
    trip_project_code: Optional[str] = Form(None),
    business_purpose: Optional[str] = Form(None),
    multilingual_notes: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    emp = db.query(Employee).filter(Employee.employee_id == employee_id).first()
    if not emp:
        raise HTTPException(400, f"Invalid employee_id: {employee_id}")

    filename = file.filename or "receipt"
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, f"Unsupported file type '{ext}'. Allowed: JPG, JPEG, PNG, PDF.")

    contents = await file.read()
    if not contents or len(contents) == 0:
        raise HTTPException(400, "Uploaded file is empty.")
    if len(contents) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(400, "File size exceeds 15 MB limit.")

    stored_name = f"{uuid.uuid4().hex}{ext}"
    file_path = settings.UPLOAD_DIR / stored_name
    with open(file_path, "wb") as f:
        f.write(contents)

    sha256 = compute_sha256(str(file_path))
    phash = compute_average_hash(str(file_path)) if ext != ".pdf" else None

    parsed_date = None
    if expense_date:
        try:
            parsed_date = date.fromisoformat(expense_date)
        except Exception:
            parsed_date = None

    claim = ExpenseClaim(
        claim_number=_gen_claim_number(db),
        employee_id=employee_id,
        trip_project_code=trip_project_code or None,
        business_purpose=business_purpose or None,
        multilingual_notes=multilingual_notes or None,
        expense_date=parsed_date,
        has_receipt=True,
        submission_date=settings.REFERENCE_DATE,
        approval_status="Pending Review",
        is_confirmed=False,
    )
    db.add(claim)
    db.flush()

    rf = ReceiptFile(
        claim_id=claim.id,
        original_filename=filename,
        stored_filename=stored_name,
        file_path=str(file_path),
        content_type=file.content_type or "application/octet-stream",
        file_size=len(contents),
        sha256_hash=sha256,
        perceptual_hash=phash,
    )
    db.add(rf)
    db.flush()

    # Run OCR + Groq extraction pipeline
    run_extraction_pipeline(db, claim, str(file_path), rf.content_type)

    # Create initial pending Manager approval record
    db.add(Approval(
        claim_id=claim.id,
        stage="Manager",
        approver_id=emp.manager_id,
        status="Pending",
    ))

    # Run initial policy audit so reviewer immediately sees findings
    audit_claim(db, claim)
    db.commit()
    db.refresh(claim)

    return serialize_claim(claim, include_details=True)


@router.post("/claims/manual")
def create_manual_claim(payload: ManualClaimCreateIn, db: Session = Depends(get_db)):
    emp = db.query(Employee).filter(Employee.employee_id == payload.employee_id).first()
    if not emp:
        raise HTTPException(400, f"Invalid employee_id: {payload.employee_id}")

    claim = ExpenseClaim(
        claim_number=_gen_claim_number(db),
        employee_id=payload.employee_id,
        trip_project_code=payload.trip_project_code or None,
        business_purpose=payload.business_purpose or None,
        multilingual_notes=payload.multilingual_notes or None,
        vendor_name=payload.vendor_name,
        normalized_vendor=normalize_vendor(payload.vendor_name),
        vendor_address=payload.vendor_address,
        bill_number=payload.bill_number,
        expense_date=payload.expense_date,
        expense_time=payload.expense_time,
        city=payload.city,
        category=payload.category,
        subcategory=payload.subcategory,
        currency=payload.currency or "INR",
        subtotal=Decimal(str(payload.subtotal)) if payload.subtotal is not None else None,
        gst_amount=Decimal(str(payload.gst_amount)) if payload.gst_amount is not None else None,
        gst_percentage=Decimal(str(payload.gst_percentage)) if payload.gst_percentage is not None else None,
        total_amount=Decimal(str(payload.total_amount)) if payload.total_amount is not None else None,
        amount_in_words_mismatch=bool(payload.amount_in_words_mismatch),
        payment_method=payload.payment_method,
        has_receipt=bool(payload.has_receipt),
        hotel_check_in=payload.hotel_check_in,
        hotel_check_out=payload.hotel_check_out,
        num_nights=payload.num_nights,
        includes_breakfast=bool(payload.includes_breakfast),
        hotel_has_company_gstin=bool(payload.hotel_has_company_gstin),
        hotel_has_employee_name=bool(payload.hotel_has_employee_name),
        employee_name_on_receipt=payload.employee_name_on_receipt,
        meal_type=payload.meal_type,
        attendee_count=payload.attendee_count,
        attendee_names=payload.attendee_names,
        travel_class=payload.travel_class,
        prior_approval_ref=payload.prior_approval_ref,
        submission_date=settings.REFERENCE_DATE,
        is_confirmed=payload.confirm_and_audit,
        approval_status="Pending Review",
    )
    db.add(claim)
    db.flush()

    if payload.line_items:
        for li in payload.line_items:
            db.add(ExpenseLineItem(
                claim_id=claim.id,
                name=li.name,
                quantity=Decimal(str(li.quantity)),
                unit_price=Decimal(str(li.unit_price)) if li.unit_price is not None else None,
                amount=Decimal(str(li.amount)),
                category=li.category or claim.category,
                is_non_reimbursable=li.is_non_reimbursable,
                non_reimbursable_reason=li.non_reimbursable_reason,
            ))
        db.flush()

    db.add(Approval(claim_id=claim.id, stage="Manager", approver_id=emp.manager_id, status="Pending"))
    audit_claim(db, claim)
    db.commit()
    db.refresh(claim)
    return serialize_claim(claim, include_details=True)


@router.get("/claims")
def list_claims(
    employee_id: Optional[str] = None,
    department: Optional[str] = None,
    category: Optional[str] = None,
    audit_outcome: Optional[str] = None,
    approval_status: Optional[str] = None,
    is_duplicate: Optional[bool] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
):
    q = db.query(ExpenseClaim)
    if employee_id:
        q = q.filter(ExpenseClaim.employee_id == employee_id)
    if category:
        q = q.filter(ExpenseClaim.category == category)
    if audit_outcome:
        q = q.filter(ExpenseClaim.overall_audit_outcome == audit_outcome)
    if approval_status:
        q = q.filter(ExpenseClaim.approval_status == approval_status)
    if is_duplicate is not None:
        q = q.filter(ExpenseClaim.is_duplicate == is_duplicate)
    claims = q.order_by(desc(ExpenseClaim.id)).all()

    if department:
        claims = [c for c in claims if c.employee and c.employee.department == department]
    if search:
        s = search.lower().strip()
        claims = [
            c for c in claims
            if s in (c.claim_number or "").lower()
            or s in (c.vendor_name or "").lower()
            or s in (c.bill_number or "").lower()
            or s in ((c.employee.name if c.employee else "") or "").lower()
        ]
    return [serialize_claim(c) for c in claims]


@router.get("/claims/{claim_id}")
def get_claim(claim_id: int, db: Session = Depends(get_db)):
    claim = db.query(ExpenseClaim).filter(ExpenseClaim.id == claim_id).first()
    if not claim:
        raise HTTPException(404, "Claim not found")
    return serialize_claim(claim, include_details=True)


@router.put("/claims/{claim_id}")
def update_claim(claim_id: int, payload: ClaimUpdateIn, db: Session = Depends(get_db)):
    claim = db.query(ExpenseClaim).filter(ExpenseClaim.id == claim_id).first()
    if not claim:
        raise HTTPException(404, "Claim not found")

    data = payload.model_dump(exclude_unset=True)
    line_items_data = data.pop("line_items", None)
    confirm_and_audit = data.pop("confirm_and_audit", False)

    decimal_fields = {"subtotal", "gst_amount", "gst_percentage", "total_amount"}
    for key, val in data.items():
        if key in decimal_fields and val is not None:
            setattr(claim, key, Decimal(str(val)))
        else:
            setattr(claim, key, val)

    if line_items_data is not None:
        db.query(ExpenseLineItem).filter(ExpenseLineItem.claim_id == claim.id).delete()
        for li in line_items_data:
            db.add(ExpenseLineItem(
                claim_id=claim.id,
                name=li["name"],
                quantity=Decimal(str(li.get("quantity", 1.0))),
                unit_price=Decimal(str(li["unit_price"])) if li.get("unit_price") is not None else None,
                amount=Decimal(str(li["amount"])),
                category=li.get("category") or claim.category,
                is_non_reimbursable=bool(li.get("is_non_reimbursable", False)),
                non_reimbursable_reason=li.get("non_reimbursable_reason"),
            ))

    # Preserve corrected JSON in ExtractedReceiptData for audit history
    if claim.extracted_data:
        claim.extracted_data.corrected_json = payload.model_dump(mode="json", exclude_unset=True)

    if confirm_and_audit:
        claim.is_confirmed = True

    db.flush()
    audit_claim(db, claim)
    db.commit()
    db.refresh(claim)
    return serialize_claim(claim, include_details=True)


@router.delete("/claims/{claim_id}")
def delete_claim(claim_id: int, db: Session = Depends(get_db)):
    claim = db.query(ExpenseClaim).filter(ExpenseClaim.id == claim_id).first()
    if not claim:
        raise HTTPException(404, "Claim not found")
    db.delete(claim)
    db.commit()
    return {"deleted": True, "id": claim_id}


@router.post("/claims/{claim_id}/approve")
def approve_claim_action(claim_id: int, payload: ApprovalActionIn, db: Session = Depends(get_db)):
    claim = db.query(ExpenseClaim).filter(ExpenseClaim.id == claim_id).first()
    if not claim:
        raise HTTPException(404, "Claim not found")

    action = payload.action.strip()
    if action in ("Reject", "Request Info") and not (payload.note or "").strip():
        raise HTTPException(400, f"A note is required when performing '{action}'.")

    prev_status = claim.approval_status

    if action == "Approve":
        if payload.stage == "Finance Head":
            claim.approval_status = "Approved"
        else:
            if claim.requires_finance_head:
                claim.approval_status = "Pending Finance Head"
            else:
                claim.approval_status = "Approved"
        ap_status = "Approved"
    elif action == "Reject":
        claim.approval_status = "Rejected"
        ap_status = "Rejected"
    elif action == "Request Info":
        claim.approval_status = "Needs Info"
        ap_status = "Needs Info"
    else:
        raise HTTPException(400, "Invalid action. Use Approve, Reject, or Request Info.")

    ap = Approval(
        claim_id=claim.id,
        stage=payload.stage,
        approver_id=payload.approver_id,
        status=ap_status,
        note=payload.note,
        decided_at=datetime.utcnow(),
    )
    db.add(ap)

    db.add(ApprovalHistory(
        claim_id=claim.id,
        action=action,
        stage=payload.stage,
        actor_name=payload.actor_name,
        note=payload.note,
        previous_status=prev_status,
        new_status=claim.approval_status,
    ))
    db.commit()
    db.refresh(claim)
    return serialize_claim(claim, include_details=True)


@router.get("/files/{file_id}")
def serve_receipt_file(file_id: int, db: Session = Depends(get_db)):
    rf = db.query(ReceiptFile).filter(ReceiptFile.id == file_id).first()
    if not rf or not os.path.exists(rf.file_path):
        raise HTTPException(404, "File not found")
    return FileResponse(rf.file_path, media_type=rf.content_type, filename=rf.original_filename)


# --- Policies ---
@router.get("/policies")
def list_policies(db: Session = Depends(get_db)):
    rules = db.query(PolicyRule).order_by(PolicyRule.code).all()
    return [
        {
            "id": r.id,
            "code": r.code,
            "name": r.name,
            "description": r.description,
            "is_enabled": r.is_enabled,
            "parameters": r.parameters,
            "version": r.version,
            "updated_at": r.updated_at.isoformat() if r.updated_at else None,
        }
        for r in rules
    ]


@router.put("/policies/{code}")
def update_policy(code: str, payload: PolicyUpdateIn, db: Session = Depends(get_db)):
    rule = db.query(PolicyRule).filter(PolicyRule.code == code).first()
    if not rule:
        raise HTTPException(404, f"Policy {code} not found")

    prev_params = dict(rule.parameters or {})
    if payload.name is not None:
        rule.name = payload.name
    if payload.description is not None:
        rule.description = payload.description
    if payload.is_enabled is not None:
        rule.is_enabled = payload.is_enabled
    if payload.parameters is not None:
        rule.parameters = payload.parameters
    rule.version += 1

    db.add(PolicyVersion(
        policy_code=rule.code,
        version=rule.version,
        previous_parameters=prev_params,
        new_parameters=rule.parameters,
        is_enabled=rule.is_enabled,
        changed_by=payload.changed_by,
        change_note=payload.change_note or "Updated via Policy Settings",
    ))
    db.commit()
    db.refresh(rule)
    return {
        "code": rule.code,
        "name": rule.name,
        "description": rule.description,
        "is_enabled": rule.is_enabled,
        "parameters": rule.parameters,
        "version": rule.version,
    }


@router.post("/policies")
def create_policy(payload: PolicyCreateIn, db: Session = Depends(get_db)):
    if db.query(PolicyRule).filter(PolicyRule.code == payload.code).first():
        raise HTTPException(400, f"Policy code {payload.code} already exists")
    rule = PolicyRule(
        code=payload.code,
        name=payload.name,
        description=payload.description,
        is_enabled=payload.is_enabled,
        parameters=payload.parameters,
        version=1,
    )
    db.add(rule)
    db.add(PolicyVersion(
        policy_code=rule.code,
        version=1,
        previous_parameters=None,
        new_parameters=rule.parameters,
        is_enabled=rule.is_enabled,
        changed_by=payload.changed_by,
        change_note=payload.change_note,
    ))
    db.commit()
    db.refresh(rule)
    return {"code": rule.code, "name": rule.name, "is_enabled": rule.is_enabled, "parameters": rule.parameters, "version": rule.version}


@router.post("/policies/rerun-audits")
def rerun_all_audits(db: Session = Depends(get_db)):
    claims = db.query(ExpenseClaim).order_by(ExpenseClaim.id.asc()).all()
    for c in claims:
        audit_claim(db, c)
    db.commit()
    return {"re_audited_claims": len(claims)}


# --- Reports ---
def _build_report_rows(
    db: Session,
    month: Optional[int] = None,
    year: Optional[int] = None,
    employee_id: Optional[str] = None,
    department: Optional[str] = None,
    category: Optional[str] = None,
) -> List[dict]:
    q = db.query(ExpenseClaim)
    if year:
        q = q.filter(extract("year", ExpenseClaim.expense_date) == year)
    if month:
        q = q.filter(extract("month", ExpenseClaim.expense_date) == month)
    if employee_id:
        q = q.filter(ExpenseClaim.employee_id == employee_id)
    if category:
        q = q.filter(ExpenseClaim.category == category)
    claims = q.all()
    if department:
        claims = [c for c in claims if c.employee and c.employee.department == department]

    grouped = {}
    for c in claims:
        eid = c.employee_id
        if eid not in grouped:
            grouped[eid] = {
                "Employee ID": eid,
                "Employee Name": c.employee.name if c.employee else eid,
                "Department": c.employee.department if c.employee else "",
                "Total Claimed (INR)": 0.0,
                "Eligible Amount (INR)": 0.0,
                "Approved Amount (INR)": 0.0,
                "Rejected Amount (INR)": 0.0,
                "Pending Amount (INR)": 0.0,
                "Policy Violations": 0,
                "Duplicate Claims": 0,
                "Approval Status": "Pending",
                "_statuses": set(),
            }
        g = grouped[eid]
        amt = float(c.total_amount or 0)
        elig = float(c.eligible_amount or 0)
        if c.is_duplicate:
            g["Duplicate Claims"] += 1
        else:
            g["Total Claimed (INR)"] += amt
            g["Eligible Amount (INR)"] += elig
            if c.approval_status == "Approved":
                g["Approved Amount (INR)"] += elig
            elif c.approval_status == "Rejected":
                g["Rejected Amount (INR)"] += amt
            else:
                g["Pending Amount (INR)"] += amt
        if c.overall_audit_outcome in ("Over limit", "Not reimbursable", "Needs info"):
            g["Policy Violations"] += 1
        g["_statuses"].add(c.approval_status)

    rows = []
    for g in grouped.values():
        sts = g.pop("_statuses")
        if sts == {"Approved"}:
            g["Approval Status"] = "Approved"
        elif "Rejected" in sts and len(sts) == 1:
            g["Approval Status"] = "Rejected"
        elif "Pending Finance Head" in sts:
            g["Approval Status"] = "Pending Finance Head"
        elif "Needs Info" in sts:
            g["Approval Status"] = "Needs Info"
        else:
            g["Approval Status"] = "Pending Review"
        for k in ("Total Claimed (INR)", "Eligible Amount (INR)", "Approved Amount (INR)", "Rejected Amount (INR)", "Pending Amount (INR)"):
            g[k] = round(g[k], 2)
        rows.append(g)
    return sorted(rows, key=lambda x: x["Employee ID"])


@router.get("/reports/summary")
def report_summary(
    month: Optional[int] = None,
    year: Optional[int] = None,
    employee_id: Optional[str] = None,
    department: Optional[str] = None,
    category: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return _build_report_rows(db, month, year, employee_id, department, category)


@router.get("/reports/export/csv")
def export_report_csv(
    month: Optional[int] = None,
    year: Optional[int] = None,
    employee_id: Optional[str] = None,
    department: Optional[str] = None,
    category: Optional[str] = None,
    db: Session = Depends(get_db),
):
    rows = _build_report_rows(db, month, year, employee_id, department, category)
    data = generate_csv_bytes(rows)
    return StreamingResponse(
        iter([data]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=claimguard_expense_report.csv"},
    )


@router.get("/reports/export/pdf")
def export_report_pdf(
    month: Optional[int] = None,
    year: Optional[int] = None,
    employee_id: Optional[str] = None,
    department: Optional[str] = None,
    category: Optional[str] = None,
    db: Session = Depends(get_db),
):
    rows = _build_report_rows(db, month, year, employee_id, department, category)
    title = f"Expense Audit Report ({year or 'All'}-{month or 'All'})"
    pdf_bytes = generate_pdf_bytes(rows, title=title)
    return StreamingResponse(
        iter([pdf_bytes]),
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=claimguard_expense_report.pdf"},
    )
