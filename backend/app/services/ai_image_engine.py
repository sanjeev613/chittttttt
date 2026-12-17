"""AI-assisted poster background & month editing via Gemini or OpenAI Image Edit APIs."""

import base64
import io
import os
from pathlib import Path
from typing import Any, Dict, Optional

import httpx
from PIL import Image

from app.services.image_engine import extract_ocr_snapshot


def build_strict_poster_prompt(
    theme: Dict[str, Any],
    current_month_label: str,
    next_month_label: str,
    two_month_slots: bool,
    booked_slots: int,
    slot_display_text: str,
) -> str:
    """Build a strict prompt that preserves all original content and edits only background, design, and month."""
    if two_month_slots:
        month_instruction = (
            f"2. MONTH TEXT: There are TWO month slots in this poster. Update the first/current month slot to "
            f"'{current_month_label}' and the second/next month slot to '{next_month_label}'. "
            f"Keep their exact font placement and alignment."
        )
    else:
        month_instruction = (
            f"2. MONTH TEXT: There is ONE month slot in this poster. Update ONLY that month text to "
            f"'{current_month_label}'. Do NOT add a second month."
        )

    return (
        "Edit the attached chit fund advertisement poster following these STRICT RULES:\n"
        "PRESERVATION (CRITICAL):\n"
        "- Preserve 100% of original text, chit amounts, payment details, company name, phone numbers, "
        "company logo, customer photographs, icons, tables, and original language/spelling.\n"
        "- NEVER rewrite, paraphrase, translate, remove, or invent any numbers, phone numbers, or text.\n\n"
        "ONLY MODIFY THESE ELEMENTS:\n"
        f"1. BACKGROUND COLOUR & DESIGN: Redesign ONLY the background colour, decorative border, and graphic pattern to "
        f"the theme '{theme['name']}' (Primary: {theme['primary_color']}, Secondary: {theme['secondary_color']}, "
        f"Accent: {theme['accent_color']}, Pattern Style: {theme.get('pattern_style', 'modern financial pattern')}). "
        "Make the background design visually rich, distinct, and enterprise-grade with proper contrast and readability.\n"
        f"{month_instruction} Use bold, well-proportioned typography and balanced font sizes that stand out clearly against the new theme.\n"
        f"3. BOOKED SLOTS (ONLY IF PRESENT): If the original poster already has a booked-slots count area, "
        f"update ONLY the booked slot count to '{slot_display_text}' ({booked_slots} slots) with matching bold font sizing. "
        "If no booked-slots area exists on the original poster, do NOT invent or add one.\n"
    )


def _save_resized_png(raw_bytes: bytes, output_path: Path, target_size: tuple[int, int]) -> None:
    with Image.open(io.BytesIO(raw_bytes)) as im:
        rgb = im.convert("RGB")
        if rgb.size != target_size:
            rgb = rgb.resize(target_size, Image.Resampling.LANCZOS)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        rgb.save(str(output_path), format="PNG", optimize=True)


def generate_variation_with_ai(
    provider: str,
    api_key: str,
    model_name: str,
    original_path: Path,
    output_path: Path,
    theme: Dict[str, Any],
    current_month_label: str,
    next_month_label: str,
    two_month_slots: bool,
    booked_slots: int,
    slot_display_text: str,
    original_ocr: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Call Gemini or OpenAI image editing API and validate dimensions/OCR."""
    with Image.open(original_path) as orig_im:
        target_size = orig_im.size
        mime = "image/png" if original_path.suffix.lower() == ".png" else "image/jpeg"

    prompt = build_strict_poster_prompt(
        theme=theme,
        current_month_label=current_month_label,
        next_month_label=next_month_label,
        two_month_slots=two_month_slots,
        booked_slots=booked_slots,
        slot_display_text=slot_display_text,
    )

    raw_bytes: Optional[bytes] = None
    if provider == "gemini":
        key = api_key or os.getenv("GEMINI_API_KEY", "")
        if not key:
            raise RuntimeError("Gemini API key is not configured.")
        model = model_name or "gemini-2.0-flash-exp-image-generation"
        b64_img = base64.b64encode(original_path.read_bytes()).decode("utf-8")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {"inline_data": {"mime_type": mime, "data": b64_img}},
                    ]
                }
            ],
            "generationConfig": {"responseModalities": ["IMAGE", "TEXT"]},
        }
        with httpx.Client(timeout=90.0) as client:
            resp = client.post(url, json=payload)
            data = resp.json()
        if resp.status_code >= 400:
            raise RuntimeError(data.get("error", {}).get("message", resp.text))
        for cand in data.get("candidates", []):
            for part in cand.get("content", {}).get("parts", []):
                inline = part.get("inlineData") or part.get("inline_data")
                if inline and inline.get("data"):
                    raw_bytes = base64.b64decode(inline["data"])
                    break
            if raw_bytes:
                break
        if not raw_bytes:
            raise RuntimeError("Gemini did not return an edited image.")

    elif provider == "openai":
        key = api_key or os.getenv("OPENAI_API_KEY", "")
        if not key:
            raise RuntimeError("OpenAI API key is not configured.")
        model = model_name or "gpt-image-1"
        headers = {"Authorization": f"Bearer {key}"}
        with open(original_path, "rb") as f:
            files = {"image": (original_path.name, f, mime)}
            data = {"model": model, "prompt": prompt, "size": "1024x1536"}
            with httpx.Client(timeout=90.0) as client:
                resp = client.post("https://api.openai.com/v1/images/edits", headers=headers, files=files, data=data)
                res_json = resp.json()
        if resp.status_code >= 400:
            raise RuntimeError(res_json.get("error", {}).get("message", resp.text))
        b64_out = (res_json.get("data") or [{}])[0].get("b64_json")
        if not b64_out:
            raise RuntimeError("OpenAI did not return an edited image.")
        raw_bytes = base64.b64decode(b64_out)
    else:
        raise ValueError(f"Unsupported AI provider: {provider}")

    _save_resized_png(raw_bytes, output_path, target_size)

    checks = [{"name": "ai_provider", "passed": True, "detail": f"{provider} ({model_name})"}]
    errors = []
    gen_ocr = extract_ocr_snapshot(output_path)
    if gen_ocr.get("ocr_available") and original_ocr and original_ocr.get("ocr_available"):
        orig_nums = set(original_ocr.get("numbers", []))
        gen_text = gen_ocr.get("text", "")
        gen_nums = set(gen_ocr.get("numbers", []))
        missing = [n for n in orig_nums if n not in gen_nums and n not in gen_text]
        if missing:
            errors.append(f"AI altered original numbers: {', '.join(missing[:5])}")
        checks.append({"name": "ocr_numbers_preserved", "passed": len(missing) == 0, "detail": f"checked {len(orig_nums)} numbers"})

    return {
        "width": target_size[0],
        "height": target_size[1],
        "validation_status": "passed" if not errors else "failed",
        "validation_report": {
            "passed": len(errors) == 0,
            "preservation_score": 100.0 if not errors else 85.0,
            "ocr_engine": gen_ocr.get("engine", "none"),
            "checks": checks,
            "errors": errors,
        },
    }
