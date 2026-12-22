from datetime import date
from sqlalchemy.orm import Session
from app.models.models import Company, Employee, TripProject, CityTier, PolicyRule, PolicyVersion
from app.config.settings import settings

EMPLOYEES_DATA = [
    ("E001", "Aarav Mehta", "emp001@example.com", "Sales", "Consultant", "Bengaluru", "E029"),
    ("E002", "Sneha Reddy", "emp002@example.com", "Delivery", "Consultant", "Hyderabad", "E029"),
    ("E003", "Rohit Kumar", "emp003@example.com", "Support", "Consultant", "Hyderabad", "E029"),
    ("E004", "Divya Nair", "emp004@example.com", "Consulting", "Consultant", "Bengaluru", "E029"),
    ("E005", "Vikram Singh", "emp005@example.com", "Sales", "Consultant", "Pune", "E029"),
    ("E006", "Pooja Sharma", "emp006@example.com", "Delivery", "Consultant", "Hyderabad", "E029"),
    ("E007", "Sandeep Rao", "emp007@example.com", "Support", "Consultant", "Bengaluru", "E029"),
    ("E008", "Ayesha Siddiqui", "emp008@example.com", "Consulting", "Consultant", "Pune", "E029"),
    ("E009", "Kiran Goud", "emp009@example.com", "Sales", "Consultant", "Hyderabad", "E029"),
    ("E010", "Meera Iyer", "emp010@example.com", "Delivery", "Consultant", "Bengaluru", "E029"),
    ("E011", "Nikhil Joshi", "emp011@example.com", "Support", "Consultant", "Pune", "E029"),
    ("E012", "Lavanya P", "emp012@example.com", "Consulting", "Consultant", "Hyderabad", "E029"),
    ("E013", "Arvind Menon", "emp013@example.com", "Sales", "Consultant", "Bengaluru", "E029"),
    ("E014", "Swathi K", "emp014@example.com", "Delivery", "Consultant", "Pune", "E029"),
    ("E015", "Imran Ali", "emp015@example.com", "Support", "Consultant", "Hyderabad", "E030"),
    ("E016", "Deepa Pillai", "emp016@example.com", "Consulting", "Consultant", "Bengaluru", "E030"),
    ("E017", "Manoj Yadav", "emp017@example.com", "Sales", "Consultant", "Pune", "E030"),
    ("E018", "Harika V", "emp018@example.com", "Delivery", "Consultant", "Hyderabad", "E030"),
    ("E019", "Suresh Babu", "emp019@example.com", "Support", "Consultant", "Bengaluru", "E030"),
    ("E020", "Ritika Bose", "emp020@example.com", "Consulting", "Consultant", "Pune", "E030"),
    ("E021", "Gaurav Saxena", "emp021@example.com", "Sales", "Consultant", "Hyderabad", "E030"),
    ("E022", "Anusha M", "emp022@example.com", "Delivery", "Consultant", "Bengaluru", "E030"),
    ("E023", "Prakash Hegde", "emp023@example.com", "Support", "Consultant", "Pune", "E030"),
    ("E024", "Farhan Qureshi", "emp024@example.com", "Consulting", "Consultant", "Hyderabad", "E030"),
    ("E025", "Bhavana S", "emp025@example.com", "Sales", "Consultant", "Bengaluru", "E030"),
    ("E026", "Ajay Patil", "emp026@example.com", "Delivery", "Consultant", "Pune", "E030"),
    ("E027", "Neelima Ch", "emp027@example.com", "Support", "Consultant", "Hyderabad", "E030"),
    ("E028", "Rahul Verghese", "emp028@example.com", "Finance", "Finance Head", "Bengaluru", "E030"),
    ("E029", "Shalini Gupta", "emp029@example.com", "Sales", "Manager", "Pune", "E028"),
    ("E030", "Venkatesh N", "emp030@example.com", "Delivery", "Manager", "Hyderabad", "E028"),
]

TRIPS_DATA = [
    ("TR-101", "Trip", "Client workshop", "Hyderabad", date(2026, 12, 7), date(2026, 12, 9), "E001"),
    ("TR-102", "Trip", "Go-live support", "Pune", date(2026, 12, 10), date(2026, 12, 11), "E002"),
    ("TR-103", "Trip", "Site audit", "Nagpur", date(2026, 12, 14), date(2026, 12, 15), "E003"),
    ("PR-201", "Project", "Retail analytics", "Hyderabad", date(2026, 10, 1), date(2027, 3, 31), "E004"),
    ("CL-301", "Client", "Kaveri Infrastructure", "Chennai", date(2026, 12, 1), date(2026, 12, 31), "E005"),
]

TIER_1_CITIES = ["Mumbai", "Delhi NCR", "Delhi", "New Delhi", "Gurugram", "Noida", "Bengaluru", "Bangalore", "Hyderabad", "Chennai", "Kolkata"]
TIER_2_CITIES = ["Pune", "Ahmedabad", "Jaipur", "Visakhapatnam", "Vizag", "Kochi", "Lucknow", "Chandigarh"]

POLICY_RULES_DATA = [
    {
        "code": "P1",
        "name": "Submission Window",
        "description": "Expenses must be submitted within 30 days of the expense date (relative to reference date 2026-12-22).",
        "parameters": {"max_days": 30},
    },
    {
        "code": "P2",
        "name": "Receipt Requirement",
        "description": "Receipt required above ₹200. Expenses ≤ ₹200 without receipt capped at ₹1,000 per employee per month.",
        "parameters": {"receipt_required_above": 200, "monthly_no_receipt_cap": 1000},
    },
    {
        "code": "P3",
        "name": "Hotel Expenses",
        "description": "Max hotel limit per night excluding GST by city tier. Must include company GSTIN and employee name.",
        "parameters": {"tier_1_limit": 5500, "tier_2_limit": 4000, "tier_3_limit": 2500},
    },
    {
        "code": "P4",
        "name": "Meals While Travelling",
        "description": "Combined daily meal cap including GST by city tier. Separate breakfast not reimbursable if hotel includes breakfast.",
        "parameters": {"tier_1_limit": 1000, "tier_2_limit": 800, "tier_3_limit": 600},
    },
    {
        "code": "P5",
        "name": "Client Meals",
        "description": "Max ₹1,500 per head including GST. Attendee names and business purpose mandatory.",
        "parameters": {"per_head_limit": 1500},
    },
    {
        "code": "P6",
        "name": "Local Travel",
        "description": "Combined daily local travel (Cab, Auto, Metro, Ride-hailing, Airport transfers) cap of ₹1,500 including GST.",
        "parameters": {"daily_limit": 1500},
    },
    {
        "code": "P7",
        "name": "Intercity Travel",
        "description": "Flights must be Economy; trains up to 2nd AC. Flights above ₹10,000 require prior approval reference.",
        "parameters": {"flight_approval_threshold": 10000, "allowed_flight_classes": ["Economy"], "allowed_train_classes": ["2nd AC", "2AC", "3rd AC", "3AC", "Sleeper", "Chair Car", "CC", "AC Chair Car"]},
    },
    {
        "code": "P8",
        "name": "Laundry",
        "description": "Reimbursable only for trips longer than 3 nights. Maximum ₹400 per day.",
        "parameters": {"min_nights": 3, "daily_limit": 400},
    },
    {
        "code": "P9",
        "name": "Non-Reimbursable Expenses",
        "description": "Alcohol, tobacco, minibar, in-room entertainment, fines/penalties, and personal purchases are non-reimbursable.",
        "parameters": {"keywords": ["alcohol", "beer", "wine", "whisky", "whiskey", "vodka", "rum", "liquor", "bar", "tobacco", "cigarette", "cigar", "smoke", "minibar", "mini bar", "in-room entertainment", "movie", "pay-per-view", "fine", "penalty", "challan", "personal"]},
    },
    {
        "code": "P10",
        "name": "Duplicate Detection",
        "description": "Detects duplicates by bill number, normalized vendor + date + amount, file hash, or image similarity.",
        "parameters": {"similarity_threshold": 10},
    },
    {
        "code": "P11",
        "name": "Business Purpose",
        "description": "Every claim must include a Trip, Client, or Project reference or business purpose note.",
        "parameters": {"require_reference": True},
    },
    {
        "code": "P12",
        "name": "Approval Requirements",
        "description": "Every claim requires manager approval. Monthly totals above ₹25,000 require additional Finance Head approval.",
        "parameters": {"finance_head_threshold": 25000},
    },
]


def seed_database(db: Session):
    # 1. Company
    if not db.query(Company).filter(Company.gstin == settings.COMPANY_GSTIN).first():
        db.add(Company(
            name=settings.COMPANY_NAME,
            gstin=settings.COMPANY_GSTIN,
            head_office=settings.HEAD_OFFICE,
            currency=settings.CURRENCY,
            reference_date=settings.REFERENCE_DATE,
        ))
        db.flush()

    # 2. Employees (insert without manager_id first to satisfy FK constraint, then link)
    existing_emps = {e.employee_id for e in db.query(Employee.employee_id).all()}
    for emp_id, name, email, dept, desig, city, mgr_id in EMPLOYEES_DATA:
        if emp_id not in existing_emps:
            db.add(Employee(
                employee_id=emp_id,
                name=name,
                email=email,
                department=dept,
                designation=desig,
                base_city=city,
                manager_id=None,
            ))
    db.flush()
    for emp_id, _, _, _, _, _, mgr_id in EMPLOYEES_DATA:
        emp = db.query(Employee).filter(Employee.employee_id == emp_id).first()
        if emp and emp.manager_id != mgr_id:
            emp.manager_id = mgr_id
    db.flush()

    # 3. Trips & Projects
    existing_trips = {t.code for t in db.query(TripProject.code).all()}
    for code, ref_type, name, city, start_d, end_d, emp_id in TRIPS_DATA:
        if code not in existing_trips:
            db.add(TripProject(
                code=code,
                ref_type=ref_type,
                name=name,
                city=city,
                start_date=start_d,
                end_date=end_d,
                employee_id=emp_id,
            ))
    db.flush()

    # 4. City Tiers
    existing_cities = {c.city_name.lower() for c in db.query(CityTier.city_name).all()}
    for city in TIER_1_CITIES:
        if city.lower() not in existing_cities:
            db.add(CityTier(city_name=city, tier=1))
            existing_cities.add(city.lower())
    for city in TIER_2_CITIES:
        if city.lower() not in existing_cities:
            db.add(CityTier(city_name=city, tier=2))
            existing_cities.add(city.lower())
    db.flush()

    # 5. Policy Rules
    existing_policies = {p.code for p in db.query(PolicyRule.code).all()}
    for p in POLICY_RULES_DATA:
        if p["code"] not in existing_policies:
            db.add(PolicyRule(
                code=p["code"],
                name=p["name"],
                description=p["description"],
                is_enabled=True,
                parameters=p["parameters"],
                version=1,
            ))
            db.add(PolicyVersion(
                policy_code=p["code"],
                version=1,
                previous_parameters=None,
                new_parameters=p["parameters"],
                is_enabled=True,
                changed_by="System Seed",
                change_note="Initial policy configuration",
            ))
    db.commit()
