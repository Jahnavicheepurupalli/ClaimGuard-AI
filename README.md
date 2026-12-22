# ClaimGuard AI — AI-Powered Expense Claim Auditor

**Tagline:** Upload. Extract. Validate. Approve.  
**Company:** Meridian Services Pvt Ltd (`GSTIN: 36AAAAA0000A1Z5`, Currency: `INR`, Reference Date: `2026-12-22`)

ClaimGuard AI is a full-stack expense claim auditing platform built with **FastAPI**, **SQLAlchemy** (SQLite default, PostgreSQL compatible), **Groq API** (multilingual vision & text extraction), and **React + Vite + Tailwind CSS**.

---

## Features Implemented

- **Master Dataset Seeding**: 30 employees (`E001`–`E030`) with manager hierarchy (`E029`, `E030`, Finance Head `E028`), 5 trips/projects (`TR-101`–`CL-301`), Tier 1 / Tier 2 / Tier 3 city lookup, and all editable policies (`P1`–`P12`).
- **Receipt Upload & AI Extraction**: Drag-and-drop JPG/JPEG/PNG/PDF upload, PyMuPDF text extraction, optional multilingual Tesseract OCR (`eng+hin+tel`), and Groq API structured JSON extraction with graceful manual fallback.
- **Deterministic Policy Engine (P1–P12)**:
  - **P1**: 30-day submission window against fixed reference date `2026-12-22`
  - **P2**: Receipt required above ₹200; monthly no-receipt cap of ₹1,000
  - **P3**: Hotel limits (excl. GST) by city tier + GSTIN & employee name checks + breakfast inclusion
  - **P4**: Daily aggregated meal limits (incl. GST) by city tier + hotel breakfast conflict
  - **P5**: Client meals ₹1,500/head (incl. GST) + mandatory attendee names
  - **P6**: Daily aggregated local travel cap ₹1,500 (incl. GST)
  - **P7**: Intercity travel class checks + flight > ₹10,000 prior approval
  - **P8**: Laundry only for trips > 3 nights (max ₹400/day)
  - **P9**: Non-reimbursable line-item separation (alcohol, tobacco, minibar, fines, etc.)
  - **P10**: Cross-employee duplicate detection (bill number, normalized vendor + date + amount, SHA-256, perceptual image hash)
  - **P11**: Mandatory business purpose / trip reference
  - **P12**: Separate Manager & Finance Head approval (> ₹25,000/month)
- **Finance Review & Approval**: Side-by-side receipt preview, editable fields, full audit history, required notes on Reject / Request Info.
- **Editable Policy Settings**: Update any P1–P12 limit in the database and rerun audits without touching Python code.
- **Month-End Reports**: Live filtered summaries exported as **CSV** (Pandas) and **PDF** (ReportLab).

---

## Quick Start

### 1. Backend (FastAPI)

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env   # then add your GROQ_API_KEY
uvicorn app.main:app --reload --port 8000
```

API docs will be available at `http://localhost:8000/docs`.

### 2. Frontend (React + Vite)

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

### 3. Run Policy Engine Tests

```powershell
cd backend
pytest -v
```
