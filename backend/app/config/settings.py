import os
from datetime import date
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env")


class Settings:
    PROJECT_NAME: str = "ClaimGuard AI"
    VERSION: str = "1.0.0"

    COMPANY_NAME: str = "Meridian Services Pvt Ltd"
    COMPANY_GSTIN: str = "36AAAAA0000A1Z5"
    HEAD_OFFICE: str = "Hyderabad"
    CURRENCY: str = "INR"

    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    GROQ_MODEL: str = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
    GROQ_VISION_MODEL: str = os.getenv("GROQ_VISION_MODEL", "")

    DATABASE_URL: str = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'claimguard.db'}")
    UPLOAD_DIR: Path = Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "uploads")))
    REFERENCE_DATE_STR: str = os.getenv("REFERENCE_DATE", "2026-12-22")

    @property
    def REFERENCE_DATE(self) -> date:
        try:
            return date.fromisoformat(self.REFERENCE_DATE_STR)
        except Exception:
            return date(2026, 12, 22)

    @property
    def CORS_ORIGINS(self) -> list[str]:
        raw = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
        return [o.strip() for o in raw.split(",") if o.strip()]


settings = Settings()
settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
