import json
import time
import re
import urllib.error
import urllib.request
from typing import Any

GEMINI_MODELS = ["gemini-2.5-flash", "gemini-2.0-flash"]
TRANSIENT_HTTP = {408, 429, 500, 502, 503, 504}

def validate_triad_schema(payload: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(payload, dict):
        return ["Root payload must be a JSON object."]
    for section in ("po", "grn", "invoice"):
        if section not in payload or not isinstance(payload[section], dict):
            errors.append(f"Missing object '{section}'.")
            continue
        items = payload[section].get("items")
        if not isinstance(items, list) or not items:
            errors.append(f"'{section}.items' must be a non-empty list.")
            continue
        for idx, item in enumerate(items):
            if not isinstance(item, dict):
                errors.append(f"'{section}.items[{idx}]' must be an object.")
                continue
            if not isinstance(item.get("description"), str) or not item["description"].strip():
                errors.append(f"'{section}.items[{idx}].description' invalid.")
            if not isinstance(item.get("quantity"), (int, float)):
                errors.append(f"'{section}.items[{idx}].quantity' must be numeric.")
            if section in ("po", "invoice") and not isinstance(item.get("unit_price"), (int, float)):
                errors.append(f"'{section}.items[{idx}].unit_price' must be numeric.")
    inv = payload.get("invoice", {})
    if isinstance(inv, dict):
        for f in ("declared_subtotal", "tax_amount", "declared_total"):
            if not isinstance(inv.get(f), (int, float)):
                errors.append(f"'invoice.{f}' must be numeric.")
    return errors

def _call_gemini(prompt: str, api_key: str) -> str:
    for model in GEMINI_MODELS:
        gen_cfg: dict[str, Any] = {
            "temperature": 0.0,
            "maxOutputTokens": 2048,
            "responseMimeType": "application/json",
        }
        if model == "gemini-2.5-flash":
            gen_cfg["thinkingConfig"] = {"thinkingBudget": 0}
        body_bytes = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": gen_cfg,
        }).encode("utf-8")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        for attempt in range(3):
            req = urllib.request.Request(url, data=body_bytes, headers={"Content-Type": "application/json"}, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=25) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                raw = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                return re.sub(r"^```(?:json)?\s*|\s*```$", "", raw)
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    break
                if e.code in TRANSIENT_HTTP and attempt < 2:
                    time.sleep(5 * (attempt + 1))
                    continue
                raise
            except (urllib.error.URLError, TimeoutError):
                if attempt < 2:
                    time.sleep(5 * (attempt + 1))
                    continue
                raise
    raise RuntimeError("No Gemini model endpoint succeeded.")

def extract_with_self_healing(case: dict[str, str], api_key: str, max_retries: int = 2) -> tuple[dict[str, Any], int]:
    base_prompt = (
        "Extract structured 3-way procurement documents (PO, GRN, Invoice) into strict raw JSON.\n"
        "Return ONLY valid JSON with exact schema:\n"
        '{"vendor": str, "po": {"doc_ref": str, "items": [{"description": str, "quantity": float, "unit_price": float}]}, '
        '"grn": {"doc_ref": str, "items": [{"description": str, "quantity": float}]}, '
        '"invoice": {"doc_ref": str, "items": [{"description": str, "quantity": float, "unit_price": float}], '
        '"declared_subtotal": float, "tax_amount": float, "declared_total": float}}\n'
        "CRITICAL: Preserve exact numbers from source documents without fixing math discrepancies.\n\n"
        f"PO_TEXT: {case['po_text']}\nGRN_TEXT: {case['grn_text']}\nINVOICE_TEXT: {case['inv_text']}\n"
    )
    last_raw = ""
    last_errors: list[str] = []
    for attempt in range(max_retries + 1):
        prompt = base_prompt if attempt == 0 else (
            f"Previous JSON failed validation: {json.dumps(last_errors)}\nPREVIOUS: {last_raw}\nReturn ONLY corrected raw JSON."
        )
        last_raw = _call_gemini(prompt, api_key)
        try:
            parsed = json.loads(last_raw)
        except json.JSONDecodeError as je:
            last_errors = [f"JSONDecodeError: {je}"]
            continue
        last_errors = validate_triad_schema(parsed)
        if not last_errors:
            return parsed, attempt
    raise ValueError(f"Self-healing exhausted retries for {case['case_id']}: {last_errors}")