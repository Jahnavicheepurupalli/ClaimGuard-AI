import base64
import json
import logging
import re
from typing import Dict, Any, Optional, Tuple, List
from app.config.settings import settings

try:
    from groq import Groq
except ImportError:
    Groq = None

logger = logging.getLogger("claimguard.groq")

_CACHED_MODELS: Optional[List[str]] = None

PREFERRED_TEXT_MODELS = [
    "llama-3.3-70b-versatile",
    "llama-3.1-70b-versatile",
    "llama-3.1-8b-instant",
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "qwen/qwen3-32b",
    "gemma2-9b-it",
    "mixtral-8x7b-32768",
]

VISION_KEYWORDS = ("vision", "scout", "maverick", "llava", "pixtral", "4o")

SYSTEM_PROMPT = """You are ClaimGuard AI, an expert multilingual expense receipt parser for Meridian Services Pvt Ltd (GSTIN: 36AAAAA0000A1Z5, Currency: INR).
The receipt may be in English, Hindi, Telugu, or mixed languages.

CRITICAL RULES:
1. Extract ONLY information actually visible in the receipt text or image.
2. NEVER fabricate or guess missing values. Use null for any unreadable or missing field.
3. Preserve employee names, invoice numbers, and numeric values accurately.
4. Normalize expense_date to YYYY-MM-DD ONLY when confidently understood; otherwise null.
5. Do NOT confuse subtotal (excl. GST), GST amount, and total_amount (incl. GST).
6. Check whether the amount in words matches the amount in figures. Set amount_in_words_mismatch=true if they disagree.
7. Identify non-reimbursable line items (alcohol, beer, wine, whisky, tobacco, cigarette, minibar, in-room entertainment, fines, penalties, personal purchases).
8. Return ONLY a valid JSON object matching the schema below—no markdown fences, no extra prose.

Required JSON schema:
{
  "employee_name_on_receipt": string | null,
  "vendor_name": string | null,
  "vendor_address": string | null,
  "bill_number": string | null,
  "expense_date": "YYYY-MM-DD" | null,
  "expense_time": string | null,
  "category": "Hotel" | "Meals" | "Client Meals" | "Local Travel" | "Intercity Travel" | "Laundry" | "Other" | null,
  "subcategory": string | null,
  "city": string | null,
  "subtotal": number | null,
  "gst_amount": number | null,
  "gst_percentage": number | null,
  "total_amount": number | null,
  "currency": "INR",
  "payment_method": string | null,
  "hotel_check_in": "YYYY-MM-DD" | null,
  "hotel_check_out": "YYYY-MM-DD" | null,
  "num_nights": number | null,
  "includes_breakfast": boolean,
  "hotel_has_company_gstin": boolean,
  "hotel_has_employee_name": boolean,
  "meal_type": "Breakfast" | "Lunch" | "Dinner" | "Snack" | null,
  "attendee_count": number | null,
  "travel_class": string | null,
  "prior_approval_ref": string | null,
  "amount_in_words_mismatch": boolean,
  "detected_language": string | null,
  "line_items": [
    {
      "name": string,
      "quantity": number,
      "unit_price": number | null,
      "amount": number,
      "category": string | null,
      "is_non_reimbursable": boolean,
      "non_reimbursable_reason": string | null
    }
  ],
  "confidence": {
    "vendor_name": number,
    "expense_date": number,
    "total_amount": number
  },
  "missing_fields": [string]
}"""


def _parse_json_response(text: str) -> Optional[Dict[str, Any]]:
    if not text:
        return None
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except Exception:
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except Exception:
                return None
    return None


def _encode_image_base64(image_path: str) -> Optional[Tuple[str, str]]:
    try:
        with open(image_path, "rb") as f:
            data = base64.b64encode(f.read()).decode("utf-8")
        ext = image_path.lower().split(".")[-1]
        mime = "image/png" if ext == "png" else "image/jpeg"
        return data, mime
    except Exception:
        return None


def list_available_models(client, force_refresh: bool = False) -> List[str]:
    global _CACHED_MODELS
    if _CACHED_MODELS is not None and not force_refresh:
        return _CACHED_MODELS
    try:
        models = sorted(m.id for m in client.models.list().data)
        _CACHED_MODELS = models
        logger.info("Discovered %d Groq models: %s", len(models), ", ".join(models[:15]))
        return models
    except Exception as e:
        logger.warning("Failed to list Groq models: %s", e)
        return []


def resolve_text_model(client) -> Optional[str]:
    configured = (settings.GROQ_MODEL or "").strip()
    available = list_available_models(client)
    if not available:
        return configured or None
    if configured and configured in available:
        return configured
    # Pick first preferred model that is actually available
    for candidate in PREFERRED_TEXT_MODELS:
        if candidate in available:
            logger.info("Configured model '%s' unavailable; falling back to '%s'", configured, candidate)
            return candidate
    # Otherwise pick any non-whisper, non-guard, non-tts model
    skip = ("whisper", "guard", "tts", "playai", "embed")
    for m in available:
        ml = m.lower()
        if not any(s in ml for s in skip):
            logger.info("Using discovered Groq model '%s'", m)
            return m
    return configured or None


def resolve_vision_model(client) -> Optional[str]:
    configured = (settings.GROQ_VISION_MODEL or "").strip()
    available = list_available_models(client)
    if not available:
        return None
    if configured and configured in available:
        return configured
    for m in available:
        ml = m.lower()
        if any(k in ml for k in VISION_KEYWORDS):
            logger.info("Using discovered Groq vision model '%s'", m)
            return m
    return None


def _friendly_error_message(exc: Exception) -> str:
    msg = str(exc).lower()
    if "401" in msg or "invalid api key" in msg or "authentication" in msg:
        return "AI extraction is unavailable due to an invalid API key. You can enter the details manually."
    if "429" in msg or "rate limit" in msg:
        return "AI extraction is temporarily rate-limited. Please try again shortly or enter details manually."
    if "404" in msg or "model" in msg and "not found" in msg:
        return "The configured AI model is currently unavailable. Please enter the details manually."
    return "AI extraction is temporarily unavailable. You can enter the details manually."


def extract_with_groq_text(raw_text: str) -> Tuple[Optional[Dict[str, Any]], List[str]]:
    warnings: List[str] = []
    if not settings.GROQ_API_KEY:
        return None, ["AI extraction is not configured. Please enter the details manually."]
    if Groq is None:
        return None, ["AI extraction library is not installed. Please enter the details manually."]
    if not raw_text or not raw_text.strip():
        return None, ["The uploaded document contains no readable text."]

    try:
        client = Groq(api_key=settings.GROQ_API_KEY)
        model = resolve_text_model(client)
        if not model:
            return None, ["No compatible AI text model is currently available. You can enter the details manually."]

        resp = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Extract structured expense data from this receipt text:\n\n{raw_text[:8000]}"},
            ],
            temperature=0.0,
            max_tokens=1500,
        )
        content = resp.choices[0].message.content or ""
        parsed = _parse_json_response(content)
        if not parsed:
            logger.warning("Groq text model '%s' returned non-JSON content", model)
            warnings.append("Some receipt details could not be identified. Please review them.")
        return parsed, warnings
    except Exception as e:
        logger.error("Groq API text extraction error: %s", e)
        return None, [_friendly_error_message(e)]


def extract_with_groq_vision(image_path: str) -> Tuple[Optional[Dict[str, Any]], List[str]]:
    warnings: List[str] = []
    if not settings.GROQ_API_KEY:
        return None, ["AI extraction is not configured. Please enter the details manually."]
    if Groq is None:
        return None, ["AI extraction library is not installed. Please enter the details manually."]

    try:
        client = Groq(api_key=settings.GROQ_API_KEY)
        model = resolve_vision_model(client)
        if not model:
            # Skip vision cleanly when no vision-capable model is available
            logger.info("No Groq vision-capable model available on this account; skipping vision call.")
            return None, []

        encoded = _encode_image_base64(image_path)
        if not encoded:
            return None, ["Could not read image for AI analysis. Please enter details manually."]
        b64, mime = encoded

        resp = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Extract all structured receipt fields from this image accurately."},
                        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
                    ],
                },
            ],
            temperature=0.0,
            max_tokens=1500,
        )
        content = resp.choices[0].message.content or ""
        parsed = _parse_json_response(content)
        if not parsed:
            logger.warning("Groq vision model '%s' returned non-JSON content", model)
            warnings.append("Some receipt details could not be identified. Please review them.")
        return parsed, warnings
    except Exception as e:
        logger.error("Groq Vision API error: %s", e)
        return None, [_friendly_error_message(e)]
