from decimal import Decimal
from datetime import date
from sqlalchemy.orm import Session
from sqlalchemy import extract
from app.models.models import ExpenseClaim, CityTier


MEAL_CATEGORIES = {"Meals", "Meal", "Food", "Dining", "Breakfast", "Lunch", "Dinner"}
LOCAL_TRAVEL_CATEGORIES = {"Local Travel", "Cab", "Auto", "Metro", "Ride-hailing", "Airport Transfer", "Taxi"}


def get_city_tier(db: Session, city: str | None) -> int:
    if not city:
        return 3
    city_clean = city.strip().lower()
    record = db.query(CityTier).filter(CityTier.city_name.ilike(city_clean)).first()
    if record:
        return record.tier
    # Substring fallback for variants like "Hyderabad, Telangana"
    all_tiers = db.query(CityTier).all()
    for t in all_tiers:
        if t.city_name.lower() in city_clean:
            return t.tier
    return 3


def get_daily_meal_total(db: Session, employee_id: str, expense_date: date, exclude_duplicates: bool = True) -> Decimal:
    claims = (
        db.query(ExpenseClaim)
        .filter(
            ExpenseClaim.employee_id == employee_id,
            ExpenseClaim.expense_date == expense_date,
        )
        .all()
    )
    total = Decimal("0.00")
    for c in claims:
        if exclude_duplicates and c.is_duplicate:
            continue
        if (c.category or "").strip() in MEAL_CATEGORIES:
            if c.total_amount is not None:
                total += Decimal(str(c.total_amount))
    return total


def get_daily_local_travel_total(db: Session, employee_id: str, expense_date: date, exclude_duplicates: bool = True) -> Decimal:
    claims = (
        db.query(ExpenseClaim)
        .filter(
            ExpenseClaim.employee_id == employee_id,
            ExpenseClaim.expense_date == expense_date,
        )
        .all()
    )
    total = Decimal("0.00")
    for c in claims:
        if exclude_duplicates and c.is_duplicate:
            continue
        if (c.category or "").strip() in LOCAL_TRAVEL_CATEGORIES:
            if c.total_amount is not None:
                total += Decimal(str(c.total_amount))
    return total


def has_hotel_breakfast_on_date(db: Session, employee_id: str, expense_date: date, exclude_claim_id: int) -> bool:
    hotels = (
        db.query(ExpenseClaim)
        .filter(
            ExpenseClaim.employee_id == employee_id,
            ExpenseClaim.id != exclude_claim_id,
            ExpenseClaim.category.in_(["Hotel", "Accommodation", "Lodging"]),
            ExpenseClaim.includes_breakfast == True,
        )
        .all()
    )
    for h in hotels:
        if h.hotel_check_in and h.hotel_check_out:
            # Breakfast covers mornings after check-in up to check-out day
            if h.hotel_check_in <= expense_date <= h.hotel_check_out:
                return True
        elif h.expense_date == expense_date:
            return True
    return False


def get_monthly_no_receipt_total(db: Session, employee_id: str, year: int, month: int) -> Decimal:
    claims = (
        db.query(ExpenseClaim)
        .filter(
            ExpenseClaim.employee_id == employee_id,
            ExpenseClaim.has_receipt == False,
            extract("year", ExpenseClaim.expense_date) == year,
            extract("month", ExpenseClaim.expense_date) == month,
        )
        .all()
    )
    total = Decimal("0.00")
    for c in claims:
        if c.is_duplicate:
            continue
        if c.total_amount is not None:
            total += Decimal(str(c.total_amount))
    return total


def get_monthly_employee_total(db: Session, employee_id: str, year: int, month: int) -> Decimal:
    claims = (
        db.query(ExpenseClaim)
        .filter(
            ExpenseClaim.employee_id == employee_id,
            extract("year", ExpenseClaim.expense_date) == year,
            extract("month", ExpenseClaim.expense_date) == month,
        )
        .all()
    )
    total = Decimal("0.00")
    for c in claims:
        if c.is_duplicate:
            continue
        if c.total_amount is not None:
            total += Decimal(str(c.total_amount))
    return total
