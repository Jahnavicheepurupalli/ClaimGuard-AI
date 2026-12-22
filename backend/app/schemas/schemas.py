from typing import Optional, List, Any
from datetime import date, datetime
from pydantic import BaseModel, Field


class LineItemIn(BaseModel):
    name: str
    quantity: float = 1.0
    unit_price: Optional[float] = None
    amount: float
    category: Optional[str] = None
    is_non_reimbursable: bool = False
    non_reimbursable_reason: Optional[str] = None


class ClaimUpdateIn(BaseModel):
    employee_id: Optional[str] = None
    trip_project_code: Optional[str] = None
    business_purpose: Optional[str] = None
    multilingual_notes: Optional[str] = None
    vendor_name: Optional[str] = None
    vendor_address: Optional[str] = None
    bill_number: Optional[str] = None
    expense_date: Optional[date] = None
    expense_time: Optional[str] = None
    city: Optional[str] = None
    category: Optional[str] = None
    subcategory: Optional[str] = None
    currency: Optional[str] = "INR"
    subtotal: Optional[float] = None
    gst_amount: Optional[float] = None
    gst_percentage: Optional[float] = None
    total_amount: Optional[float] = None
    amount_in_words_mismatch: Optional[bool] = False
    payment_method: Optional[str] = None
    has_receipt: Optional[bool] = True
    hotel_check_in: Optional[date] = None
    hotel_check_out: Optional[date] = None
    num_nights: Optional[int] = None
    includes_breakfast: Optional[bool] = False
    hotel_has_company_gstin: Optional[bool] = False
    hotel_has_employee_name: Optional[bool] = False
    employee_name_on_receipt: Optional[str] = None
    meal_type: Optional[str] = None
    attendee_count: Optional[int] = None
    attendee_names: Optional[str] = None
    travel_class: Optional[str] = None
    prior_approval_ref: Optional[str] = None
    line_items: Optional[List[LineItemIn]] = None
    confirm_and_audit: bool = False


class ManualClaimCreateIn(ClaimUpdateIn):
    employee_id: str
    has_receipt: bool = False
    confirm_and_audit: bool = True


class ApprovalActionIn(BaseModel):
    action: str = Field(..., description="Approve, Reject, or Request Info")
    stage: str = Field(default="Manager", description="Manager or Finance Head")
    actor_name: str = Field(default="Finance Reviewer")
    approver_id: Optional[str] = None
    note: Optional[str] = None


class PolicyUpdateIn(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    is_enabled: Optional[bool] = None
    parameters: Optional[dict[str, Any]] = None
    changed_by: str = "Finance Admin"
    change_note: Optional[str] = None


class PolicyCreateIn(BaseModel):
    code: str
    name: str
    description: Optional[str] = None
    is_enabled: bool = True
    parameters: dict[str, Any] = Field(default_factory=dict)
    changed_by: str = "Finance Admin"
    change_note: Optional[str] = "New policy rule created"
