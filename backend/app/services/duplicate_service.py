import re
import hashlib
from decimal import Decimal
from typing import Optional, Tuple
from sqlalchemy.orm import Session
from PIL import Image
from app.models.models import ExpenseClaim, ReceiptFile


def normalize_vendor(name: Optional[str]) -> str:
    if not name:
        return ""
    s = name.lower().strip()
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    # Remove common legal suffixes
    s = re.sub(r"\b(pvt|ltd|private|limited|llp|inc|corp|co|services|restaurant|hotel|india)\b", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def compute_sha256(file_path: str) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_average_hash(file_path: str) -> Optional[str]:
    """Compute a simple 64-bit average hash (aHash) for image similarity checks."""
    try:
        img = Image.open(file_path).convert("L").resize((8, 8))
        pixels = list(img.getdata())
        avg = sum(pixels) / len(pixels)
        bits = "".join("1" if p >= avg else "0" for p in pixels)
        return f"{int(bits, 2):016x}"
    except Exception:
        return None


def hamming_distance(hex1: str, hex2: str) -> int:
    try:
        return bin(int(hex1, 16) ^ int(hex2, 16)).count("1")
    except Exception:
        return 64


def check_duplicate(
    db: Session,
    claim: ExpenseClaim,
    similarity_threshold: int = 10,
) -> Tuple[bool, Optional[int], Optional[str]]:
    """
    Checks across ALL employees and ALL previously saved claims for duplicates.
    Returns (is_duplicate, original_claim_id, reason).
    """
    others = (
        db.query(ExpenseClaim)
        .filter(ExpenseClaim.id != claim.id)
        .order_by(ExpenseClaim.id.asc())
        .all()
    )

    # 1. Exact bill number match
    if claim.bill_number and claim.bill_number.strip():
        bill_norm = claim.bill_number.strip().lower()
        for other in others:
            if other.bill_number and other.bill_number.strip().lower() == bill_norm:
                return (
                    True,
                    other.id,
                    f"Exact bill number '{claim.bill_number}' already submitted in claim {other.claim_number} ({other.employee_id}).",
                )

    # 2. Normalized vendor + expense_date + total_amount match
    norm_v = claim.normalized_vendor or normalize_vendor(claim.vendor_name)
    if norm_v and claim.expense_date and claim.total_amount is not None:
        claim_amt = Decimal(str(claim.total_amount))
        for other in others:
            other_v = other.normalized_vendor or normalize_vendor(other.vendor_name)
            if other_v == norm_v and other.expense_date == claim.expense_date and other.total_amount is not None:
                if abs(Decimal(str(other.total_amount)) - claim_amt) <= Decimal("0.50"):
                    return (
                        True,
                        other.id,
                        f"Same vendor ('{other.vendor_name}'), date ({claim.expense_date}), and amount (₹{claim_amt}) found in claim {other.claim_number} ({other.employee_id}).",
                    )

    # 3. File SHA-256 and perceptual hash similarity
    my_files = db.query(ReceiptFile).filter(ReceiptFile.claim_id == claim.id).all()
    if my_files:
        other_files = db.query(ReceiptFile).filter(ReceiptFile.claim_id != claim.id).all()
        for mf in my_files:
            for of in other_files:
                if mf.sha256_hash and of.sha256_hash and mf.sha256_hash == of.sha256_hash:
                    orig = db.query(ExpenseClaim).filter(ExpenseClaim.id == of.claim_id).first()
                    if orig:
                        return (
                            True,
                            orig.id,
                            f"Identical receipt file (SHA-256 match) already uploaded in claim {orig.claim_number} ({orig.employee_id}).",
                        )
                if mf.perceptual_hash and of.perceptual_hash:
                    dist = hamming_distance(mf.perceptual_hash, of.perceptual_hash)
                    if dist <= similarity_threshold:
                        orig = db.query(ExpenseClaim).filter(ExpenseClaim.id == of.claim_id).first()
                        if orig:
                            return (
                                True,
                                orig.id,
                                f"Receipt image appears visually similar (distance {dist}/64) to claim {orig.claim_number} ({orig.employee_id}). Flagged for human review.",
                            )

    return False, None, None
