from datetime import date
from decimal import Decimal
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.db import Base
from app.database.seed import seed_database
from app.models.models import ExpenseClaim, ExpenseLineItem
from app.services.policy_engine import audit_claim, OUTCOME_WITHIN, OUTCOME_OVER, OUTCOME_NEEDS_INFO, OUTCOME_DUPLICATE, OUTCOME_NON_REIMB


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    seed_database(db)
    try:
        yield db
    finally:
        db.close()


def _make_claim(db, idx=1, **kwargs):
    defaults = dict(
        claim_number=f"TEST-{idx:04d}",
        employee_id="E001",
        trip_project_code="TR-101",
        business_purpose="Client meeting",
        vendor_name=f"Vendor {idx}",
        bill_number=f"BILL-{idx:04d}",
        expense_date=date(2026, 12, 10),
        city="Hyderabad",
        category="Meals",
        subtotal=Decimal("500.00"),
        gst_amount=Decimal("25.00"),
        total_amount=Decimal("525.00"),
        has_receipt=True,
        submission_date=date(2026, 12, 22),
    )
    defaults.update(kwargs)
    c = ExpenseClaim(**defaults)
    db.add(c)
    db.flush()
    return c


def test_hotel_hyderabad_within_policy(db_session):
    c = _make_claim(
        db_session, idx=1, category="Hotel", city="Hyderabad",
        subtotal=Decimal("5000.00"), gst_amount=Decimal("600.00"), total_amount=Decimal("5600.00"),
        num_nights=1, hotel_has_company_gstin=True, hotel_has_employee_name=True,
    )
    res = audit_claim(db_session, c)
    p3 = [r for r in res if r.policy_reference == "P3"]
    assert all(r.status == OUTCOME_WITHIN for r in p3)
    assert c.overall_audit_outcome == OUTCOME_WITHIN


def test_hotel_hyderabad_over_limit(db_session):
    c = _make_claim(
        db_session, idx=2, category="Hotel", city="Hyderabad",
        subtotal=Decimal("6000.00"), gst_amount=Decimal("720.00"), total_amount=Decimal("6720.00"),
        num_nights=1, hotel_has_company_gstin=True, hotel_has_employee_name=True,
    )
    res = audit_claim(db_session, c)
    p3 = [r for r in res if r.policy_reference == "P3" and r.status == OUTCOME_OVER]
    assert len(p3) == 1
    assert p3[0].excess_amount == Decimal("500.00")


def test_daily_meals_aggregation_over_limit(db_session):
    _make_claim(db_session, idx=3, category="Meals", city="Hyderabad", total_amount=Decimal("700.00"), expense_date=date(2026, 12, 11))
    c2 = _make_claim(db_session, idx=4, category="Meals", city="Hyderabad", total_amount=Decimal("500.00"), expense_date=date(2026, 12, 11))
    res = audit_claim(db_session, c2)
    p4 = [r for r in res if r.policy_reference == "P4"]
    assert any(r.status == OUTCOME_OVER and r.claimed_amount == Decimal("1200.00") for r in p4)


def test_pune_tier2_meals_within_policy(db_session):
    c = _make_claim(db_session, idx=5, category="Meals", city="Pune", total_amount=Decimal("700.00"))
    res = audit_claim(db_session, c)
    p4 = [r for r in res if r.policy_reference == "P4"]
    assert any(r.status == OUTCOME_WITHIN for r in p4)


def test_local_cab_daily_over_limit(db_session):
    _make_claim(db_session, idx=6, category="Local Travel", city="Hyderabad", total_amount=Decimal("900.00"), expense_date=date(2026, 12, 12))
    c2 = _make_claim(db_session, idx=7, category="Cab", city="Hyderabad", total_amount=Decimal("700.00"), expense_date=date(2026, 12, 12))
    res = audit_claim(db_session, c2)
    p6 = [r for r in res if r.policy_reference == "P6"]
    assert any(r.status == OUTCOME_OVER and r.excess_amount == Decimal("100.00") for r in p6)


def test_no_receipt_rules(db_session):
    c_small = _make_claim(db_session, idx=8, has_receipt=False, total_amount=Decimal("150.00"))
    res_small = audit_claim(db_session, c_small)
    assert any(r.policy_reference == "P2" and r.status == OUTCOME_WITHIN for r in res_small)

    c_large = _make_claim(db_session, idx=9, has_receipt=False, total_amount=Decimal("500.00"))
    res_large = audit_claim(db_session, c_large)
    assert any(r.policy_reference == "P2" and r.status == OUTCOME_NEEDS_INFO for r in res_large)


def test_duplicate_detection(db_session):
    _make_claim(db_session, idx=10, vendor_name="Taj Hotel", bill_number="INV-999", expense_date=date(2026, 12, 10), total_amount=Decimal("1200.00"))
    c_dup = _make_claim(db_session, idx=11, employee_id="E002", vendor_name="Taj Hotel", bill_number="INV-999", expense_date=date(2026, 12, 10), total_amount=Decimal("1200.00"))
    audit_claim(db_session, c_dup)
    assert c_dup.is_duplicate is True
    assert c_dup.overall_audit_outcome == OUTCOME_DUPLICATE
    assert c_dup.eligible_amount == Decimal("0.00")


def test_alcohol_non_reimbursable_line_item(db_session):
    c = _make_claim(db_session, idx=12, category="Hotel", city="Hyderabad", subtotal=Decimal("4000.00"), total_amount=Decimal("4500.00"), num_nights=1, hotel_has_company_gstin=True, hotel_has_employee_name=True)
    db_session.add(ExpenseLineItem(claim_id=c.id, name="Room Charge", quantity=1, amount=Decimal("4000.00")))
    db_session.add(ExpenseLineItem(claim_id=c.id, name="Kingfisher Beer", quantity=1, amount=Decimal("500.00")))
    db_session.flush()
    audit_claim(db_session, c)
    assert c.non_reimbursable_amount == Decimal("500.00")
    assert c.eligible_amount == Decimal("4000.00")
    assert c.overall_audit_outcome == OUTCOME_NON_REIMB


def test_stale_claim_over_30_days(db_session):
    c = _make_claim(db_session, idx=13, expense_date=date(2026, 11, 1))
    res = audit_claim(db_session, c)
    assert any(r.policy_reference == "P1" and r.status == OUTCOME_NEEDS_INFO for r in res)


def test_flight_over_10000_needs_approval(db_session):
    c = _make_claim(db_session, idx=14, category="Intercity Travel", subcategory="Flight", travel_class="Economy", total_amount=Decimal("12000.00"), prior_approval_ref=None)
    res = audit_claim(db_session, c)
    assert any(r.policy_reference == "P7" and r.status == OUTCOME_NEEDS_INFO for r in res)


def test_finance_head_threshold_over_25000(db_session):
    c = _make_claim(db_session, idx=15, category="Intercity Travel", subcategory="Flight", travel_class="Economy", total_amount=Decimal("27000.00"), prior_approval_ref="APR-01")
    res = audit_claim(db_session, c)
    assert c.requires_finance_head is True
    assert any(r.policy_reference == "P12" and r.status == OUTCOME_NEEDS_INFO for r in res)
