from datetime import datetime, date
from decimal import Decimal
from sqlalchemy import (
    Column, Integer, String, Text, Boolean, Date, DateTime,
    Numeric, ForeignKey, JSON, Float
)
from sqlalchemy.orm import relationship
from app.database.db import Base


class Company(Base):
    __tablename__ = "companies"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    gstin = Column(String(50), nullable=False, unique=True)
    head_office = Column(String(100), nullable=False)
    currency = Column(String(10), nullable=False, default="INR")
    reference_date = Column(Date, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class Employee(Base):
    __tablename__ = "employees"

    employee_id = Column(String(20), primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    email = Column(String(200), nullable=False, unique=True)
    department = Column(String(100), nullable=False)
    designation = Column(String(100), nullable=False)
    base_city = Column(String(100), nullable=False)
    manager_id = Column(String(20), ForeignKey("employees.employee_id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    manager = relationship("Employee", remote_side=[employee_id], backref="direct_reports")
    claims = relationship("ExpenseClaim", back_populates="employee")


class TripProject(Base):
    __tablename__ = "trips_projects"

    code = Column(String(30), primary_key=True, index=True)
    ref_type = Column(String(30), nullable=False)  # Trip, Project, Client
    name = Column(String(200), nullable=False)
    city = Column(String(100), nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    employee_id = Column(String(20), ForeignKey("employees.employee_id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    employee = relationship("Employee")


class CityTier(Base):
    __tablename__ = "city_tiers"

    id = Column(Integer, primary_key=True, index=True)
    city_name = Column(String(100), nullable=False, unique=True, index=True)
    tier = Column(Integer, nullable=False)  # 1, 2, or 3
    created_at = Column(DateTime, default=datetime.utcnow)


class PolicyRule(Base):
    __tablename__ = "policy_rules"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(20), nullable=False, unique=True, index=True)  # e.g., P1..P12
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    is_enabled = Column(Boolean, default=True, nullable=False)
    parameters = Column(JSON, nullable=False, default=dict)  # editable limits stored as JSON
    version = Column(Integer, default=1, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class PolicyVersion(Base):
    __tablename__ = "policy_versions"

    id = Column(Integer, primary_key=True, index=True)
    policy_code = Column(String(20), ForeignKey("policy_rules.code"), nullable=False, index=True)
    version = Column(Integer, nullable=False)
    previous_parameters = Column(JSON, nullable=True)
    new_parameters = Column(JSON, nullable=False)
    is_enabled = Column(Boolean, nullable=False)
    changed_by = Column(String(100), default="Finance Admin")
    change_note = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ExpenseClaim(Base):
    __tablename__ = "expense_claims"

    id = Column(Integer, primary_key=True, index=True)
    claim_number = Column(String(40), unique=True, index=True, nullable=False)
    employee_id = Column(String(20), ForeignKey("employees.employee_id"), nullable=False, index=True)
    trip_project_code = Column(String(30), ForeignKey("trips_projects.code"), nullable=True)
    business_purpose = Column(Text, nullable=True)
    multilingual_notes = Column(Text, nullable=True)

    # Expense core details (user-confirmed or extracted)
    vendor_name = Column(String(250), nullable=True)
    normalized_vendor = Column(String(250), nullable=True, index=True)
    vendor_address = Column(Text, nullable=True)
    bill_number = Column(String(100), nullable=True, index=True)
    expense_date = Column(Date, nullable=True, index=True)
    expense_time = Column(String(20), nullable=True)
    city = Column(String(100), nullable=True)
    city_tier = Column(Integer, nullable=True)
    category = Column(String(100), nullable=True, index=True)
    subcategory = Column(String(100), nullable=True)

    # Monetary fields (Decimal-safe)
    currency = Column(String(10), default="INR", nullable=False)
    subtotal = Column(Numeric(12, 2), nullable=True)        # taxable / excl. GST
    gst_amount = Column(Numeric(12, 2), nullable=True)
    gst_percentage = Column(Numeric(6, 2), nullable=True)
    total_amount = Column(Numeric(12, 2), nullable=True)    # incl. GST
    amount_in_words_mismatch = Column(Boolean, default=False)
    payment_method = Column(String(50), nullable=True)

    # Category-specific metadata
    has_receipt = Column(Boolean, default=True, nullable=False)
    hotel_check_in = Column(Date, nullable=True)
    hotel_check_out = Column(Date, nullable=True)
    num_nights = Column(Integer, nullable=True)
    includes_breakfast = Column(Boolean, default=False)
    hotel_has_company_gstin = Column(Boolean, default=False)
    hotel_has_employee_name = Column(Boolean, default=False)
    employee_name_on_receipt = Column(String(150), nullable=True)
    meal_type = Column(String(30), nullable=True)  # Breakfast, Lunch, Dinner, Snack
    attendee_count = Column(Integer, nullable=True)
    attendee_names = Column(Text, nullable=True)
    travel_class = Column(String(50), nullable=True)  # Economy, Business, 1st AC, 2nd AC, 3rd AC, Sleeper
    prior_approval_ref = Column(String(100), nullable=True)

    # Audit & aggregation outputs
    overall_audit_outcome = Column(String(40), default="Needs info", index=True)
    eligible_amount = Column(Numeric(12, 2), default=Decimal("0.00"))
    excess_amount = Column(Numeric(12, 2), default=Decimal("0.00"))
    non_reimbursable_amount = Column(Numeric(12, 2), default=Decimal("0.00"))
    is_duplicate = Column(Boolean, default=False, index=True)
    duplicate_of_claim_id = Column(Integer, nullable=True)
    duplicate_reason = Column(Text, nullable=True)
    requires_finance_head = Column(Boolean, default=False)
    is_confirmed = Column(Boolean, default=False)

    # Approval workflow status
    approval_status = Column(String(40), default="Pending Review", index=True)
    # Pending Review, Manager Approved, Pending Finance Head, Approved, Rejected, Needs Info

    submission_date = Column(Date, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    employee = relationship("Employee", back_populates="claims")
    trip_project = relationship("TripProject")
    receipt_files = relationship("ReceiptFile", back_populates="claim", cascade="all, delete-orphan")
    extracted_data = relationship("ExtractedReceiptData", back_populates="claim", uselist=False, cascade="all, delete-orphan")
    line_items = relationship("ExpenseLineItem", back_populates="claim", cascade="all, delete-orphan")
    audit_results = relationship("AuditResult", back_populates="claim", cascade="all, delete-orphan")
    approvals = relationship("Approval", back_populates="claim", cascade="all, delete-orphan")
    approval_history = relationship("ApprovalHistory", back_populates="claim", cascade="all, delete-orphan")


class ReceiptFile(Base):
    __tablename__ = "receipt_files"

    id = Column(Integer, primary_key=True, index=True)
    claim_id = Column(Integer, ForeignKey("expense_claims.id", ondelete="CASCADE"), nullable=False, index=True)
    original_filename = Column(String(255), nullable=False)
    stored_filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    content_type = Column(String(100), nullable=False)
    file_size = Column(Integer, nullable=False)
    sha256_hash = Column(String(64), nullable=True, index=True)
    perceptual_hash = Column(String(64), nullable=True, index=True)
    uploaded_at = Column(DateTime, default=datetime.utcnow)

    claim = relationship("ExpenseClaim", back_populates="receipt_files")


class ExtractedReceiptData(Base):
    __tablename__ = "extracted_receipt_data"

    id = Column(Integer, primary_key=True, index=True)
    claim_id = Column(Integer, ForeignKey("expense_claims.id", ondelete="CASCADE"), nullable=False, unique=True)
    raw_ocr_text = Column(Text, nullable=True)
    extraction_method = Column(String(50), nullable=True)  # groq_vision, ocr_groq_text, ocr_only, manual
    detected_language = Column(String(50), nullable=True)
    raw_json = Column(JSON, nullable=True)
    confidence_scores = Column(JSON, nullable=True)
    missing_fields = Column(JSON, nullable=True)
    extraction_warnings = Column(JSON, nullable=True)
    corrected_json = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    claim = relationship("ExpenseClaim", back_populates="extracted_data")


class ExpenseLineItem(Base):
    __tablename__ = "expense_line_items"

    id = Column(Integer, primary_key=True, index=True)
    claim_id = Column(Integer, ForeignKey("expense_claims.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(250), nullable=False)
    quantity = Column(Numeric(10, 2), default=Decimal("1.00"))
    unit_price = Column(Numeric(12, 2), nullable=True)
    amount = Column(Numeric(12, 2), nullable=False)
    category = Column(String(100), nullable=True)
    is_non_reimbursable = Column(Boolean, default=False)
    non_reimbursable_reason = Column(Text, nullable=True)
    audit_outcome = Column(String(40), default="Within policy")

    claim = relationship("ExpenseClaim", back_populates="line_items")


class AuditResult(Base):
    __tablename__ = "audit_results"

    id = Column(Integer, primary_key=True, index=True)
    claim_id = Column(Integer, ForeignKey("expense_claims.id", ondelete="CASCADE"), nullable=False, index=True)
    policy_reference = Column(String(20), nullable=False)  # P1..P12
    status = Column(String(40), nullable=False)  # Within policy, Over limit, Needs info, Possible duplicate, Not reimbursable
    reason = Column(Text, nullable=False)
    claimed_amount = Column(Numeric(12, 2), nullable=True)
    allowed_amount = Column(Numeric(12, 2), nullable=True)
    excess_amount = Column(Numeric(12, 2), nullable=True)
    missing_information = Column(Text, nullable=True)
    recommended_action = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    claim = relationship("ExpenseClaim", back_populates="audit_results")


class Approval(Base):
    __tablename__ = "approvals"

    id = Column(Integer, primary_key=True, index=True)
    claim_id = Column(Integer, ForeignKey("expense_claims.id", ondelete="CASCADE"), nullable=False, index=True)
    stage = Column(String(40), nullable=False)  # Manager, Finance Head
    approver_id = Column(String(20), ForeignKey("employees.employee_id"), nullable=True)
    status = Column(String(40), default="Pending", nullable=False)  # Pending, Approved, Rejected, Needs Info
    note = Column(Text, nullable=True)
    decided_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    claim = relationship("ExpenseClaim", back_populates="approvals")
    approver = relationship("Employee")


class ApprovalHistory(Base):
    __tablename__ = "approval_history"

    id = Column(Integer, primary_key=True, index=True)
    claim_id = Column(Integer, ForeignKey("expense_claims.id", ondelete="CASCADE"), nullable=False, index=True)
    action = Column(String(50), nullable=False)
    stage = Column(String(40), nullable=True)
    actor_name = Column(String(150), nullable=False)
    note = Column(Text, nullable=True)
    previous_status = Column(String(40), nullable=True)
    new_status = Column(String(40), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    claim = relationship("ExpenseClaim", back_populates="approval_history")
