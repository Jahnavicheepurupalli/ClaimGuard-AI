from decimal import Decimal
from typing import Dict, Any, List
from sqlalchemy.orm import Session
from app.models.models import (
    ExpenseClaim, PolicyRule, AuditResult, ExpenseLineItem, TripProject
)
from app.config.settings import settings
from app.services.duplicate_service import check_duplicate, normalize_vendor
from app.services.aggregation_service import (
    get_city_tier,
    get_daily_meal_total,
    get_daily_local_travel_total,
    has_hotel_breakfast_on_date,
    get_monthly_no_receipt_total,
    get_monthly_employee_total,
    MEAL_CATEGORIES,
    LOCAL_TRAVEL_CATEGORIES,
)

# Exact required audit outcome labels
OUTCOME_WITHIN = "Within policy"
OUTCOME_OVER = "Over limit"
OUTCOME_NEEDS_INFO = "Needs info"
OUTCOME_DUPLICATE = "Possible duplicate"
OUTCOME_NON_REIMB = "Not reimbursable"

OUTCOME_PRIORITY = {
    OUTCOME_DUPLICATE: 5,
    OUTCOME_NON_REIMB: 4,
    OUTCOME_OVER: 3,
    OUTCOME_NEEDS_INFO: 2,
    OUTCOME_WITHIN: 1,
}


def load_policies(db: Session) -> Dict[str, PolicyRule]:
    rules = db.query(PolicyRule).all()
    return {r.code: r for r in rules}


def _d(val) -> Decimal:
    if val is None:
        return Decimal("0.00")
    return Decimal(str(val)).quantize(Decimal("0.01"))


def audit_claim(db: Session, claim: ExpenseClaim) -> List[AuditResult]:
    """
    Deterministic policy engine applying P1 through P12.
    AI NEVER makes final policy decisions.
    """
    policies = load_policies(db)
    ref_date = settings.REFERENCE_DATE

    # Ensure normalized vendor and city tier
    claim.normalized_vendor = normalize_vendor(claim.vendor_name)
    claim.city_tier = get_city_tier(db, claim.city)

    # Clear previous audit results for this claim
    db.query(AuditResult).filter(AuditResult.claim_id == claim.id).delete()
    results: List[AuditResult] = []

    def add_result(
        policy_ref: str,
        status: str,
        reason: str,
        claimed_amount=None,
        allowed_amount=None,
        excess_amount=None,
        missing_info=None,
        recommended_action=None,
    ):
        ar = AuditResult(
            claim_id=claim.id,
            policy_reference=policy_ref,
            status=status,
            reason=reason,
            claimed_amount=_d(claimed_amount) if claimed_amount is not None else None,
            allowed_amount=_d(allowed_amount) if allowed_amount is not None else None,
            excess_amount=_d(excess_amount) if excess_amount is not None else None,
            missing_information=missing_info,
            recommended_action=recommended_action,
        )
        results.append(ar)
        db.add(ar)

    # Missing core fields check
    total_amt = _d(claim.total_amount) if claim.total_amount is not None else None
    if claim.expense_date is None:
        add_result(
            "P1",
            OUTCOME_NEEDS_INFO,
            "Expense date is missing or could not be read from the receipt.",
            missing_info="expense_date",
            recommended_action="Enter or verify the receipt date before final approval.",
        )
    if total_amt is None or total_amt <= Decimal("0.00"):
        add_result(
            "P2",
            OUTCOME_NEEDS_INFO,
            "Total expense amount is missing or unreadable.",
            missing_info="total_amount",
            recommended_action="Enter the exact total amount from the receipt.",
        )
    if claim.amount_in_words_mismatch:
        add_result(
            "P2",
            OUTCOME_NEEDS_INFO,
            "Discrepancy detected between amount in words and amount in figures.",
            claimed_amount=total_amt,
            missing_info="verified_amount",
            recommended_action="Manually verify the true invoice total.",
        )

    # P10 – Duplicate Detection (run early so duplicates aren't double-counted)
    p10 = policies.get("P10")
    if p10 and p10.is_enabled:
        threshold = int(p10.parameters.get("similarity_threshold", 10))
        is_dup, orig_id, dup_reason = check_duplicate(db, claim, similarity_threshold=threshold)
        claim.is_duplicate = is_dup
        claim.duplicate_of_claim_id = orig_id
        claim.duplicate_reason = dup_reason
        if is_dup:
            add_result(
                "P10",
                OUTCOME_DUPLICATE,
                dup_reason or "Possible duplicate claim detected.",
                claimed_amount=total_amt,
                allowed_amount=Decimal("0.00"),
                excess_amount=total_amt,
                recommended_action="Review the original claim and reject if duplicate.",
            )
        else:
            add_result(
                "P10",
                OUTCOME_WITHIN,
                "No duplicate claim found across saved records.",
                claimed_amount=total_amt,
            )

    # P1 – Submission Window (fixed reference date 2026-12-22)
    p1 = policies.get("P1")
    if p1 and p1.is_enabled and claim.expense_date is not None:
        max_days = int(p1.parameters.get("max_days", 30))
        age_days = (ref_date - claim.expense_date).days
        if age_days > max_days:
            add_result(
                "P1",
                OUTCOME_NEEDS_INFO,
                f"Expense is {age_days} days old (reference date {ref_date}), exceeding the {max_days}-day submission window.",
                claimed_amount=total_amt,
                missing_info="Stale claim justification and manager approval",
                recommended_action="Obtain written manager approval for late submission.",
            )
        else:
            add_result(
                "P1",
                OUTCOME_WITHIN,
                f"Submitted within window ({age_days} days old vs {max_days}-day limit).",
                claimed_amount=total_amt,
            )

    # P2 – Receipt Requirement
    p2 = policies.get("P2")
    if p2 and p2.is_enabled and total_amt is not None and not claim.has_receipt:
        req_above = _d(p2.parameters.get("receipt_required_above", 200))
        monthly_cap = _d(p2.parameters.get("monthly_no_receipt_cap", 1000))
        if total_amt > req_above:
            add_result(
                "P2",
                OUTCOME_NEEDS_INFO,
                f"Receipt is mandatory for expenses above ₹{req_above}. Claimed ₹{total_amt} without a receipt.",
                claimed_amount=total_amt,
                allowed_amount=Decimal("0.00"),
                excess_amount=total_amt,
                missing_info="Receipt image or PDF",
                recommended_action="Upload the supporting receipt or provide an exception justification.",
            )
        elif claim.expense_date is not None:
            monthly_no_rcpt = get_monthly_no_receipt_total(
                db, claim.employee_id, claim.expense_date.year, claim.expense_date.month
            )
            if monthly_no_rcpt > monthly_cap:
                excess = monthly_no_rcpt - monthly_cap
                add_result(
                    "P2",
                    OUTCOME_OVER,
                    f"Monthly no-receipt expenses total ₹{monthly_no_rcpt}, exceeding the ₹{monthly_cap} monthly cap by ₹{excess}.",
                    claimed_amount=monthly_no_rcpt,
                    allowed_amount=monthly_cap,
                    excess_amount=excess,
                    recommended_action="Reimburse only up to the ₹1,000 monthly cap without receipts.",
                )
            else:
                add_result(
                    "P2",
                    OUTCOME_WITHIN,
                    f"Expense of ₹{total_amt} without receipt is eligible (monthly no-receipt total ₹{monthly_no_rcpt} / ₹{monthly_cap}).",
                    claimed_amount=total_amt,
                    allowed_amount=total_amt,
                )

    # P9 – Non-Reimbursable Line Items
    non_reimb_total = Decimal("0.00")
    p9 = policies.get("P9")
    if p9 and p9.is_enabled:
        keywords = [k.lower() for k in p9.parameters.get("keywords", [])]
        for li in claim.line_items:
            name_low = (li.name or "").lower()
            matched_kw = next((kw for kw in keywords if kw in name_low), None)
            if li.is_non_reimbursable or matched_kw:
                li.is_non_reimbursable = True
                li.audit_outcome = OUTCOME_NON_REIMB
                li.non_reimbursable_reason = li.non_reimbursable_reason or f"Contains non-reimbursable item ('{matched_kw or li.name}')."
                non_reimb_total += _d(li.amount)
            else:
                li.audit_outcome = OUTCOME_WITHIN
        if non_reimb_total > Decimal("0.00"):
            elig = max(Decimal("0.00"), (total_amt or Decimal("0.00")) - non_reimb_total)
            add_result(
                "P9",
                OUTCOME_NON_REIMB,
                f"Identified ₹{non_reimb_total} in non-reimbursable line item(s). Remaining eligible amount: ₹{elig}.",
                claimed_amount=total_amt,
                allowed_amount=elig,
                excess_amount=non_reimb_total,
                recommended_action="Exclude non-reimbursable items from reimbursement.",
            )

    claim.non_reimbursable_amount = non_reimb_total

    # Category-specific rules
    cat = (claim.category or "").strip()
    excess_total = Decimal("0.00")

    # P3 – Hotel Expenses (GST-exclusive per night)
    p3 = policies.get("P3")
    if p3 and p3.is_enabled and cat in {"Hotel", "Accommodation", "Lodging"}:
        tier = claim.city_tier or 3
        limit_key = f"tier_{tier}_limit"
        per_night_limit = _d(p3.parameters.get(limit_key, 2500))

        nights = claim.num_nights
        if not nights and claim.hotel_check_in and claim.hotel_check_out:
            diff = (claim.hotel_check_out - claim.hotel_check_in).days
            nights = diff if diff > 0 else 1

        if not nights:
            add_result(
                "P3",
                OUTCOME_NEEDS_INFO,
                "Number of hotel nights cannot be determined from the invoice.",
                claimed_amount=claim.subtotal or total_amt,
                missing_info="num_nights or check-in/check-out dates",
                recommended_action="Specify check-in/check-out dates or number of nights.",
            )
        else:
            # Use GST-exclusive amount (subtotal)
            excl_gst = _d(claim.subtotal) if claim.subtotal is not None else None
            if excl_gst is None:
                add_result(
                    "P3",
                    OUTCOME_NEEDS_INFO,
                    "GST-exclusive hotel room amount is missing. Hotel limits are evaluated excluding GST.",
                    claimed_amount=total_amt,
                    missing_info="subtotal (amount excluding GST)",
                    recommended_action="Enter the taxable/GST-exclusive hotel amount.",
                )
            else:
                per_night = (excl_gst / Decimal(str(nights))).quantize(Decimal("0.01"))
                allowed_total = per_night_limit * Decimal(str(nights))
                if per_night > per_night_limit:
                    excess = excl_gst - allowed_total
                    excess_total += excess
                    add_result(
                        "P3",
                        OUTCOME_OVER,
                        f"Hotel rate ₹{per_night}/night (excl. GST) exceeds Tier {tier} limit of ₹{per_night_limit}/night.",
                        claimed_amount=excl_gst,
                        allowed_amount=allowed_total,
                        excess_amount=excess,
                        recommended_action=f"Cap reimbursement at ₹{allowed_total} (excl. GST) or request exception.",
                    )
                else:
                    add_result(
                        "P3",
                        OUTCOME_WITHIN,
                        f"Hotel rate ₹{per_night}/night (excl. GST) is within Tier {tier} limit of ₹{per_night_limit}/night.",
                        claimed_amount=excl_gst,
                        allowed_amount=allowed_total,
                    )

        if not claim.hotel_has_company_gstin:
            add_result(
                "P3",
                OUTCOME_NEEDS_INFO,
                f"Hotel invoice does not show company GSTIN ({settings.COMPANY_GSTIN}).",
                missing_info="Company GSTIN on hotel invoice",
                recommended_action="Request corrected tax invoice with Meridian Services GSTIN.",
            )
        if not claim.hotel_has_employee_name:
            add_result(
                "P3",
                OUTCOME_NEEDS_INFO,
                "Hotel invoice does not display the employee's name.",
                missing_info="Employee name on hotel invoice",
                recommended_action="Verify guest name matches employee or upload folio.",
            )

    # P4 – Meals While Travelling (Daily aggregated, GST-inclusive)
    p4 = policies.get("P4")
    if p4 and p4.is_enabled and cat in MEAL_CATEGORIES and claim.expense_date is not None:
        # Check separate breakfast conflict with hotel
        if (claim.meal_type or "").lower() == "breakfast" or "breakfast" in (claim.subcategory or "").lower():
            if has_hotel_breakfast_on_date(db, claim.employee_id, claim.expense_date, claim.id):
                add_result(
                    "P4",
                    OUTCOME_NON_REIMB,
                    "Separate breakfast expense is not reimbursable because breakfast was included in the hotel bill for this date.",
                    claimed_amount=total_amt,
                    allowed_amount=Decimal("0.00"),
                    excess_amount=total_amt,
                    recommended_action="Reject separate breakfast claim.",
                )
                claim.non_reimbursable_amount = _d(claim.non_reimbursable_amount) + (total_amt or Decimal("0.00"))

        tier = claim.city_tier or 3
        daily_limit = _d(p4.parameters.get(f"tier_{tier}_limit", 600))
        daily_total = get_daily_meal_total(db, claim.employee_id, claim.expense_date)
        if daily_total > daily_limit:
            excess = daily_total - daily_limit
            excess_total += excess
            add_result(
                "P4",
                OUTCOME_OVER,
                f"Combined daily meal expenses on {claim.expense_date} total ₹{daily_total} (incl. GST), exceeding Tier {tier} limit of ₹{daily_limit}.",
                claimed_amount=daily_total,
                allowed_amount=daily_limit,
                excess_amount=excess,
                recommended_action=f"Cap daily meal reimbursement at ₹{daily_limit}.",
            )
        else:
            add_result(
                "P4",
                OUTCOME_WITHIN,
                f"Combined daily meal expenses on {claim.expense_date} total ₹{daily_total} (incl. GST), within Tier {tier} limit of ₹{daily_limit}.",
                claimed_amount=daily_total,
                allowed_amount=daily_limit,
            )

    # P5 – Client Meals (per head, GST-inclusive)
    p5 = policies.get("P5")
    if p5 and p5.is_enabled and cat == "Client Meals":
        per_head_limit = _d(p5.parameters.get("per_head_limit", 1500))
        if not claim.attendee_names or not claim.attendee_count or claim.attendee_count < 1:
            add_result(
                "P5",
                OUTCOME_NEEDS_INFO,
                "Client meal requires attendee names and attendee count.",
                claimed_amount=total_amt,
                missing_info="attendee_names, attendee_count",
                recommended_action="Provide all attendee names and total headcount.",
            )
        elif total_amt is not None:
            per_head = (total_amt / Decimal(str(claim.attendee_count))).quantize(Decimal("0.01"))
            allowed_total = per_head_limit * Decimal(str(claim.attendee_count))
            if per_head > per_head_limit:
                excess = total_amt - allowed_total
                if not claim.prior_approval_ref:
                    excess_total += excess
                    add_result(
                        "P5",
                        OUTCOME_OVER,
                        f"Client meal ₹{per_head}/head exceeds ₹{per_head_limit}/head limit without written manager approval.",
                        claimed_amount=total_amt,
                        allowed_amount=allowed_total,
                        excess_amount=excess,
                        missing_info="Written manager approval reference",
                        recommended_action="Obtain written manager approval or cap at ₹1,500/head.",
                    )
                else:
                    add_result(
                        "P5",
                        OUTCOME_WITHIN,
                        f"Client meal ₹{per_head}/head exceeds standard limit but includes approval ref '{claim.prior_approval_ref}'.",
                        claimed_amount=total_amt,
                        allowed_amount=total_amt,
                    )
            else:
                add_result(
                    "P5",
                    OUTCOME_WITHIN,
                    f"Client meal ₹{per_head}/head is within ₹{per_head_limit}/head limit.",
                    claimed_amount=total_amt,
                    allowed_amount=allowed_total,
                )

    # P6 – Local Travel (Daily aggregated, GST-inclusive)
    p6 = policies.get("P6")
    if p6 and p6.is_enabled and cat in LOCAL_TRAVEL_CATEGORIES and claim.expense_date is not None:
        daily_limit = _d(p6.parameters.get("daily_limit", 1500))
        daily_total = get_daily_local_travel_total(db, claim.employee_id, claim.expense_date)
        if daily_total > daily_limit:
            excess = daily_total - daily_limit
            excess_total += excess
            add_result(
                "P6",
                OUTCOME_OVER,
                f"Combined local travel expenses on {claim.expense_date} total ₹{daily_total} (incl. GST), exceeding daily limit of ₹{daily_limit}.",
                claimed_amount=daily_total,
                allowed_amount=daily_limit,
                excess_amount=excess,
                recommended_action=f"Cap daily local travel reimbursement at ₹{daily_limit}.",
            )
        else:
            add_result(
                "P6",
                OUTCOME_WITHIN,
                f"Combined local travel expenses on {claim.expense_date} total ₹{daily_total} (incl. GST), within daily limit of ₹{daily_limit}.",
                claimed_amount=daily_total,
                allowed_amount=daily_limit,
            )

    # P7 – Intercity Travel
    p7 = policies.get("P7")
    if p7 and p7.is_enabled and cat in {"Intercity Travel", "Flight", "Train", "Travel"}:
        flight_threshold = _d(p7.parameters.get("flight_approval_threshold", 10000))
        sub = (claim.subcategory or cat).lower()
        t_class = (claim.travel_class or "").strip()
        if not t_class:
            add_result(
                "P7",
                OUTCOME_NEEDS_INFO,
                "Travel class (e.g., Economy, 2nd AC) is missing from the ticket.",
                claimed_amount=total_amt,
                missing_info="travel_class",
                recommended_action="Specify travel class from the ticket.",
            )
        elif "flight" in sub or "air" in sub:
            if t_class.lower() != "economy":
                add_result(
                    "P7",
                    OUTCOME_NEEDS_INFO,
                    f"Flight class '{t_class}' is not standard Economy class.",
                    claimed_amount=total_amt,
                    recommended_action="Manager exception approval required for non-Economy flights.",
                )
        elif "train" in sub or "rail" in sub:
            if t_class.lower() in {"1st ac", "1a", "first ac"}:
                add_result(
                    "P7",
                    OUTCOME_NEEDS_INFO,
                    f"Train class '{t_class}' exceeds the allowed 2nd AC limit.",
                    claimed_amount=total_amt,
                    recommended_action="Manager exception approval required.",
                )
        if ("flight" in sub or "air" in sub or t_class.lower() == "economy") and total_amt and total_amt > flight_threshold:
            if not claim.prior_approval_ref:
                add_result(
                    "P7",
                    OUTCOME_NEEDS_INFO,
                    f"Flight ticket of ₹{total_amt} exceeds ₹{flight_threshold} and lacks a prior approval reference.",
                    claimed_amount=total_amt,
                    missing_info="prior_approval_ref",
                    recommended_action="Attach prior approval reference for high-value flights.",
                )
            else:
                add_result(
                    "P7",
                    OUTCOME_WITHIN,
                    f"Flight ticket ₹{total_amt} has prior approval reference '{claim.prior_approval_ref}'.",
                    claimed_amount=total_amt,
                    allowed_amount=total_amt,
                )

    # P8 – Laundry
    p8 = policies.get("P8")
    if p8 and p8.is_enabled and cat == "Laundry":
        min_nights = int(p8.parameters.get("min_nights", 3))
        daily_limit = _d(p8.parameters.get("daily_limit", 400))
        trip = db.query(TripProject).filter(TripProject.code == claim.trip_project_code).first() if claim.trip_project_code else None
        if not trip:
            add_result(
                "P8",
                OUTCOME_NEEDS_INFO,
                "Trip duration cannot be established because no valid trip reference is linked.",
                claimed_amount=total_amt,
                missing_info="trip_project_code",
                recommended_action="Link this claim to a trip to verify > 3 nights duration.",
            )
        else:
            nights = (trip.end_date - trip.start_date).days
            if nights <= min_nights:
                add_result(
                    "P8",
                    OUTCOME_NON_REIMB,
                    f"Laundry is not reimbursable for trips of {min_nights} nights or fewer (trip {trip.code} is {nights} nights).",
                    claimed_amount=total_amt,
                    allowed_amount=Decimal("0.00"),
                    excess_amount=total_amt,
                    recommended_action="Reject laundry expense for short trips.",
                )
                claim.non_reimbursable_amount = _d(claim.non_reimbursable_amount) + (total_amt or Decimal("0.00"))
            elif total_amt and total_amt > daily_limit:
                excess = total_amt - daily_limit
                excess_total += excess
                add_result(
                    "P8",
                    OUTCOME_OVER,
                    f"Laundry expense ₹{total_amt} exceeds daily limit of ₹{daily_limit}.",
                    claimed_amount=total_amt,
                    allowed_amount=daily_limit,
                    excess_amount=excess,
                )
            else:
                add_result(
                    "P8",
                    OUTCOME_WITHIN,
                    f"Laundry expense ₹{total_amt} is eligible for {nights}-night trip ({trip.code}).",
                    claimed_amount=total_amt,
                    allowed_amount=daily_limit,
                )

    # P11 – Business Purpose
    p11 = policies.get("P11")
    if p11 and p11.is_enabled:
        if not claim.trip_project_code and not (claim.business_purpose or "").strip():
            add_result(
                "P11",
                OUTCOME_NEEDS_INFO,
                "Every claim must include a Trip, Client, or Project reference or business purpose note.",
                missing_info="trip_project_code or business_purpose",
                recommended_action="Link a Trip/Project/Client or enter a business purpose.",
            )
        else:
            add_result(
                "P11",
                OUTCOME_WITHIN,
                f"Business purpose provided ({claim.trip_project_code or claim.business_purpose}).",
            )

    # P12 – Approval Requirements (Finance Head > ₹25,000/month)
    p12 = policies.get("P12")
    if p12 and p12.is_enabled and claim.expense_date is not None:
        fh_threshold = _d(p12.parameters.get("finance_head_threshold", 25000))
        monthly_total = get_monthly_employee_total(
            db, claim.employee_id, claim.expense_date.year, claim.expense_date.month
        )
        if monthly_total > fh_threshold:
            claim.requires_finance_head = True
            add_result(
                "P12",
                OUTCOME_NEEDS_INFO,
                f"Employee monthly total (₹{monthly_total}) exceeds ₹{fh_threshold}. Additional Finance Head approval required.",
                claimed_amount=monthly_total,
                allowed_amount=fh_threshold,
                recommended_action="Route to Finance Head (E028) after Manager approval.",
            )
        else:
            claim.requires_finance_head = False
            add_result(
                "P12",
                OUTCOME_WITHIN,
                f"Monthly total (₹{monthly_total}) is within standard manager approval threshold (₹{fh_threshold}).",
                claimed_amount=monthly_total,
                allowed_amount=fh_threshold,
            )

    # Compute overall outcome (highest priority non-Within issue, else Within policy)
    if not results:
        overall = OUTCOME_WITHIN
    else:
        overall = max(results, key=lambda r: OUTCOME_PRIORITY.get(r.status, 0)).status

    claim.overall_audit_outcome = overall
    claim.excess_amount = excess_total
    if claim.is_duplicate:
        claim.eligible_amount = Decimal("0.00")
    else:
        base_amt = total_amt or Decimal("0.00")
        claim.eligible_amount = max(Decimal("0.00"), base_amt - _d(claim.non_reimbursable_amount) - excess_total)

    db.flush()
    return results
