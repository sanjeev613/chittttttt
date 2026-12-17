"""OpenCV + Pillow image compositing, OCR-assisted detection, and validation engine.

Strictly preserves all original content, logos, photographs, numbers, and text.
Never uses generative AI to redraw the poster.
"""

import hashlib
import math
import os
import re
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

try:
    import pytesseract

    _TESSERACT_CMD = shutil.which("tesseract")
    if _TESSERACT_CMD:
        pytesseract.pytesseract.tesseract_cmd = _TESSERACT_CMD
except Exception:
    pytesseract = None
    _TESSERACT_CMD = None

from app.config import BACKUPS_DIR, GENERATED_DIR, ORIGINALS_DIR


def _hex_to_rgb(hex_color: str, default: Tuple[int, int, int] = (15, 43, 91)) -> Tuple[int, int, int]:
    if not hex_color or not isinstance(hex_color, str):
        return default
    h = hex_color.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return default
    try:
        return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    except ValueError:
        return default


def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/calibrib.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/calibri.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, max(10, int(size)))
            except Exception:
                continue
    return ImageFont.load_default()


def compute_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_ocr_snapshot(image_path: Path) -> Dict[str, Any]:
    """Run OCR (if Tesseract is installed) to snapshot original text, numbers, and candidate regions."""
    img = cv2.imread(str(image_path))
    if img is None:
        return {"ocr_available": False, "text": "", "numbers": [], "blocks": []}

    if pytesseract is None or not _TESSERACT_CMD:
        return {
            "ocr_available": False,
            "engine": "none",
            "text": "",
            "numbers": [],
            "blocks": [],
            "note": "Tesseract binary not installed; use Smart Poster Template Editor to mark regions.",
        }

    try:
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        data = pytesseract.image_to_data(rgb, output_type=pytesseract.Output.DICT)
        blocks = []
        full_tokens = []
        for i, txt in enumerate(data.get("text", [])):
            cleaned = (txt or "").strip()
            conf = float(data["conf"][i]) if str(data["conf"][i]).lstrip("-").isdigit() else -1.0
            if cleaned and conf >= 30:
                full_tokens.append(cleaned)
                blocks.append(
                    {
                        "text": cleaned,
                        "x": int(data["left"][i]),
                        "y": int(data["top"][i]),
                        "w": int(data["width"][i]),
                        "h": int(data["height"][i]),
                        "conf": conf,
                    }
                )
        full_text = " ".join(full_tokens)
        numbers = re.findall(r"\b\d[\d,]{2,}\b", full_text)
        return {
            "ocr_available": True,
            "engine": "tesseract",
            "text": full_text,
            "numbers": numbers,
            "blocks": blocks,
        }
    except Exception as exc:
        return {"ocr_available": False, "engine": "error", "error": str(exc), "text": "", "numbers": [], "blocks": []}


def _render_themed_background(
    width: int,
    height: int,
    primary_hex: str,
    secondary_hex: str,
    accent_hex: str,
    pattern_style: str,
) -> Image.Image:
    """Create a rich, distinct financial-business background with patterns and ornamental frames."""
    p_rgb = np.array(_hex_to_rgb(primary_hex), dtype=np.float32)
    s_rgb = np.array(_hex_to_rgb(secondary_hex), dtype=np.float32)
    a_rgb = _hex_to_rgb(accent_hex)

    # Smooth 2D gradient base
    y_grad = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
    x_grad = np.linspace(0.0, 1.0, width, dtype=np.float32)[None, :]

    if pattern_style == "radial_mandala":
        cy, cx = 0.5, 0.5
        dist = np.sqrt((y_grad - cy) ** 2 + (x_grad - cx) ** 2)
        t = np.clip(dist * 1.4, 0.0, 1.0)[..., None]
    elif pattern_style == "diagonal_stripes":
        t = np.clip(0.55 * y_grad + 0.45 * x_grad, 0.0, 1.0)[..., None]
    else:
        t = np.clip(0.75 * y_grad + 0.25 * (1.0 - x_grad), 0.0, 1.0)[..., None]

    grad = (p_rgb * (1.0 - t) + s_rgb * t).astype(np.uint8)
    base = Image.fromarray(grad, mode="RGB").convert("RGBA")
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    if pattern_style == "art_deco_frame":
        # Royal Blue + Gold: crisp gold geometric border + corner diamonds
        margin = max(12, int(min(width, height) * 0.02))
        draw.rectangle([margin, margin, width - margin, height - margin], outline=(*a_rgb, 180), width=4)
        draw.rectangle([margin + 8, margin + 8, width - margin - 8, height - margin - 8], outline=(*a_rgb, 95), width=2)
        step = max(48, width // 14)
        for x in range(0, width + step, step):
            for y in range(0, height + step, step):
                r = 8
                draw.polygon([(x, y - r), (x + r, y), (x, y + r), (x - r, y)], outline=(*a_rgb, 28))

    elif pattern_style == "geometric_grid":
        # Emerald Green + White: crisp isometric diamond grid + corner brackets
        step = max(40, width // 16)
        for x in range(-height, width + height, step):
            draw.line([(x, 0), (x + height, height)], fill=(*a_rgb, 24), width=1)
            draw.line([(x, height), (x + height, 0)], fill=(*a_rgb, 24), width=1)
        m = max(14, int(min(width, height) * 0.022))
        b_len = max(36, int(min(width, height) * 0.08))
        for cx, cy, sx, sy in [(m, m, 1, 1), (width - m, m, -1, 1), (m, height - m, 1, -1), (width - m, height - m, -1, -1)]:
            draw.line([(cx, cy), (cx + sx * b_len, cy)], fill=(*a_rgb, 200), width=5)
            draw.line([(cx, cy), (cx, cy + sy * b_len)], fill=(*a_rgb, 200), width=5)

    elif pattern_style == "radial_mandala":
        # Burgundy + Cream: concentric ornamental arcs in corners
        for cx, cy in [(0, 0), (width, 0), (0, height), (width, height)]:
            for r in range(60, max(width, height) // 2, 42):
                draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(*a_rgb, 34), width=2)
        m = max(12, int(min(width, height) * 0.02))
        draw.rounded_rectangle([m, m, width - m, height - m], radius=24, outline=(*a_rgb, 150), width=3)

    elif pattern_style == "diagonal_stripes":
        # Purple + Silver: sleek diagonal ribbon bands
        stripe_w = max(24, width // 22)
        for offset in range(-height, width + height, stripe_w * 3):
            draw.polygon(
                [(offset, 0), (offset + stripe_w, 0), (offset + stripe_w - height // 2, height), (offset - height // 2, height)],
                fill=(*a_rgb, 22),
            )
        m = max(10, int(min(width, height) * 0.018))
        draw.rectangle([m, m, width - m, height - m], outline=(*a_rgb, 140), width=3)

    else:  # wave_ribbon (Orange + Dark Navy)
        # Flowing layered wave ribbons along top and bottom + bold accent bar
        pts_top = []
        pts_bot = []
        for x in range(0, width + 16, 16):
            y_top = int(height * 0.07 + math.sin(x / max(width, 1) * math.pi * 3.0) * (height * 0.025))
            y_bot = int(height * 0.93 + math.cos(x / max(width, 1) * math.pi * 3.0) * (height * 0.025))
            pts_top.append((x, y_top))
            pts_bot.append((x, y_bot))
        draw.polygon([(0, 0), (width, 0)] + list(reversed(pts_top)), fill=(*a_rgb, 55))
        draw.polygon(pts_bot + [(width, height), (0, height)], fill=(*a_rgb, 55))
        draw.line(pts_top, fill=(*a_rgb, 190), width=4)
        draw.line(pts_bot, fill=(*a_rgb, 190), width=4)

    combined = Image.alpha_composite(base, overlay).convert("RGB")
    return combined


def _build_background_mask(
    orig_bgr: np.ndarray,
    month_region: Optional[Dict[str, Any]],
    slot_region: Optional[Dict[str, Any]],
    protected_regions: Optional[List[Dict[str, Any]]],
    mode: str = "border_color",
) -> np.ndarray:
    """
    Build a float32 mask in [0, 1] where 1.0 = background pixel safe to replace,
    and 0.0 = original foreground pixel (text, logo, photo, gold frame) that MUST be preserved.
    Uses smooth interior color detection so ornate borders never block background detection.
    """
    h, w = orig_bgr.shape[:2]
    lab = cv2.cvtColor(orig_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    hsv = cv2.cvtColor(orig_bgr, cv2.COLOR_BGR2HSV)
    gray = cv2.cvtColor(orig_bgr, cv2.COLOR_BGR2GRAY)

    # Find smooth, low-gradient interior pixels (excludes text, borders, and detailed photos)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    grad_mag = np.sqrt(gx * gx + gy * gy)

    y0, y1 = int(h * 0.08), int(h * 0.92)
    x0, x1 = int(w * 0.08), int(w * 0.92)
    interior_mask = np.zeros((h, w), dtype=bool)
    interior_mask[y0:y1, x0:x1] = True

    # Exclude bright white/cream text and gold/yellow frames when sampling the background color
    l_ch, a_ch, b_ch = lab[:, :, 0], lab[:, :, 1], lab[:, :, 2]
    chroma = np.sqrt((a_ch - 128.0) ** 2 + (b_ch - 128.0) ** 2)
    is_white_text = (l_ch > 165.0) & (chroma < 32.0)
    is_gold = (hsv[:, :, 0] >= 14) & (hsv[:, :, 0] <= 38) & (hsv[:, :, 1] > 55) & (hsv[:, :, 2] > 60)

    smooth_bg_candidates = interior_mask & (grad_mag < 18.0) & (~is_white_text) & (~is_gold)
    if np.sum(smooth_bg_candidates) > 500:
        bg_lab = np.median(lab[smooth_bg_candidates], axis=0)
    else:
        # Fallback to outer border median
        pad = max(10, min(28, min(h, w) // 25))
        border_pixels = np.concatenate(
            [
                lab[:pad, :, :].reshape(-1, 3),
                lab[-pad:, :, :].reshape(-1, 3),
                lab[:, :pad, :].reshape(-1, 3),
                lab[:, -pad:, :].reshape(-1, 3),
            ],
            axis=0,
        )
        bg_lab = np.median(border_pixels, axis=0)

    # Soft chromaticity-weighted distance (handles radial lighting/vignette gradients)
    diff = lab - bg_lab
    diff[:, :, 0] *= 0.22
    dist = np.linalg.norm(diff, axis=2)
    mask_f = np.clip(1.0 - (dist - 18.0) / 22.0, 0.0, 1.0).astype(np.float32)

    # Protect bright white/cream text and gold/yellow frames (without blurring out background near text)
    mask_f[is_white_text] = 0.0
    mask_f[is_gold] = 0.0

    # Explicitly lock protected regions, month_region, and slot_region
    for reg in (protected_regions or []):
        rx, ry, rw, rh = int(reg.get("x", 0)), int(reg.get("y", 0)), int(reg.get("w", 0)), int(reg.get("h", 0))
        if rw > 0 and rh > 0:
            mask_f[max(0, ry) : min(h, ry + rh), max(0, rx) : min(w, rx + rw)] = 0.0

    for reg in (month_region, slot_region):
        if reg:
            rx, ry, rw, rh = int(reg.get("x", 0)), int(reg.get("y", 0)), int(reg.get("w", 0)), int(reg.get("h", 0))
            if rw > 0 and rh > 0:
                mask_f[max(0, ry) : min(h, ry + rh), max(0, rx) : min(w, rx + rw)] = 0.0

    mask_f = cv2.GaussianBlur(mask_f, (3, 3), 0)
    return np.clip(mask_f, 0.0, 1.0)


def _draw_dynamic_text_region(
    canvas: Image.Image,
    region: Dict[str, Any],
    new_text: str,
    theme_accent_hex: str,
    theme_primary_hex: str,
) -> None:
    """Replace only the marked editable region with crisp, auto-fitted dynamic text."""
    draw = ImageDraw.Draw(canvas)
    x = int(region["x"])
    y = int(region["y"])
    w = int(region["w"])
    h = int(region["h"])
    align = region.get("align", "center")
    bg_color = region.get("bg_color", "auto")
    font_color = region.get("font_color", "#FFFFFF")

    if bg_color == "auto":
        fill_rgb = _hex_to_rgb(theme_primary_hex)
        border_rgb = _hex_to_rgb(theme_accent_hex)
        draw.rounded_rectangle([x, y, x + w, y + h], radius=min(12, h // 4), fill=fill_rgb, outline=border_rgb, width=2)
    else:
        fill_rgb = _hex_to_rgb(bg_color)
        draw.rounded_rectangle([x, y, x + w, y + h], radius=min(10, h // 4), fill=fill_rgb)

    # Auto-fit font size so text never overflows or clips
    target_size = int(region.get("font_size") or max(14, int(h * 0.55)))
    pad_x = max(8, int(w * 0.06))
    pad_y = max(4, int(h * 0.12))
    font = _load_font(target_size, bold=True)

    for size in range(target_size, 9, -1):
        font = _load_font(size, bold=True)
        bbox = draw.textbbox((0, 0), new_text, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        if tw <= (w - 2 * pad_x) and th <= (h - 2 * pad_y):
            break

    bbox = draw.textbbox((0, 0), new_text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]

    if align == "left":
        tx = x + pad_x - bbox[0]
    elif align == "right":
        tx = x + w - pad_x - tw - bbox[0]
    else:
        tx = x + (w - tw) // 2 - bbox[0]

    ty = y + (h - th) // 2 - bbox[1]
    text_rgb = _hex_to_rgb(font_color, default=(255, 255, 255))
    draw.text((tx, ty), new_text, font=font, fill=text_rgb)


def validate_generated_poster(
    original_path: Path,
    generated_path: Path,
    bg_mask: np.ndarray,
    month_region: Optional[Dict[str, Any]],
    slot_region: Optional[Dict[str, Any]],
    protected_regions: Optional[List[Dict[str, Any]]],
    expected_month: str,
    expected_slots: int,
    original_ocr: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Validate generated poster against original:
    1. Exact dimensions match.
    2. Protected/foreground pixel fidelity >= 99.5%.
    3. Dynamic month and slot regions are non-empty and properly rendered.
    4. If OCR is available, verify original numbers/contacts are preserved and new month/slots appear.
    """
    checks: List[Dict[str, Any]] = []
    errors: List[str] = []

    orig = cv2.imread(str(original_path))
    gen = cv2.imread(str(generated_path))
    if orig is None or gen is None:
        return {
            "passed": False,
            "preservation_score": 0.0,
            "checks": [],
            "errors": ["Failed to read original or generated image file."],
        }

    # 1. Dimensions check
    dim_ok = orig.shape == gen.shape
    checks.append({"name": "dimensions_match", "passed": dim_ok, "detail": f"{gen.shape[1]}x{gen.shape[0]}"})
    if not dim_ok:
        errors.append(f"Image dimensions changed: expected {orig.shape[1]}x{orig.shape[0]}, got {gen.shape[1]}x{gen.shape[0]}.")
        return {"passed": False, "preservation_score": 0.0, "checks": checks, "errors": errors}

    h, w = orig.shape[:2]

    # 2. Foreground & Protected Region Preservation Check
    fg_mask = (bg_mask < 0.05).copy()
    for reg in (month_region, slot_region):
        if reg:
            rx, ry, rw, rh = int(reg["x"]), int(reg["y"]), int(reg["w"]), int(reg["h"])
            fg_mask[max(0, ry) : min(h, ry + rh), max(0, rx) : min(w, rx + rw)] = False

    # Protected regions must be 100% locked
    for idx, reg in enumerate(protected_regions or []):
        rx, ry, rw, rh = int(reg.get("x", 0)), int(reg.get("y", 0)), int(reg.get("w", 0)), int(reg.get("h", 0))
        if rw > 0 and rh > 0:
            fg_mask[max(0, ry) : min(h, ry + rh), max(0, rx) : min(w, rx + rw)] = True

    if np.any(fg_mask):
        diff = np.abs(orig.astype(np.int16) - gen.astype(np.int16)).mean(axis=2)
        preserved_ratio = float(np.mean(diff[fg_mask] < 3.0))
    else:
        preserved_ratio = 1.0

    pres_ok = preserved_ratio >= 0.995
    checks.append(
        {
            "name": "foreground_preservation",
            "passed": pres_ok,
            "detail": f"{preserved_ratio * 100:.2f}% pixel fidelity",
        }
    )
    if not pres_ok:
        errors.append(f"Original content preservation dropped to {preserved_ratio * 100:.2f}% (minimum 99.50%).")

    # 3. Dynamic region rendering check (slot_region is optional for month-only posters)
    if not month_region:
        checks.append({"name": "month_region", "passed": False, "detail": "Region not configured"})
        errors.append("month_region is not configured; mark the Month area in Smart Poster Template Editor.")
    else:
        rx, ry, rw, rh = int(month_region["x"]), int(month_region["y"]), int(month_region["w"]), int(month_region["h"])
        crop = gen[max(0, ry) : min(h, ry + rh), max(0, rx) : min(w, rx + rw)]
        std_dev = float(np.std(crop)) if crop.size else 0.0
        rendered_ok = std_dev > 5.0
        checks.append({"name": "month_region", "passed": rendered_ok, "detail": f"contrast_std={std_dev:.1f}"})
        if not rendered_ok:
            errors.append("month_region appears blank or low-contrast.")

    if slot_region:
        rx, ry, rw, rh = int(slot_region["x"]), int(slot_region["y"]), int(slot_region["w"]), int(slot_region["h"])
        crop = gen[max(0, ry) : min(h, ry + rh), max(0, rx) : min(w, rx + rw)]
        std_dev = float(np.std(crop)) if crop.size else 0.0
        rendered_ok = std_dev > 5.0
        checks.append({"name": "slot_region", "passed": rendered_ok, "detail": f"contrast_std={std_dev:.1f}"})
        if not rendered_ok:
            errors.append("slot_region appears blank or low-contrast.")
    else:
        checks.append({"name": "slot_region", "passed": True, "detail": "Skipped (month-only template)"})

    # 4. OCR verification if Tesseract is available
    gen_ocr = extract_ocr_snapshot(generated_path)
    if gen_ocr.get("ocr_available") and original_ocr and original_ocr.get("ocr_available"):
        orig_nums = set(original_ocr.get("numbers", []))
        gen_text = gen_ocr.get("text", "")
        gen_nums = set(gen_ocr.get("numbers", []))
        missing_nums = [n for n in orig_nums if n not in gen_nums and n not in gen_text]
        nums_ok = len(missing_nums) == 0
        checks.append({"name": "ocr_numbers_preserved", "passed": nums_ok, "detail": f"checked {len(orig_nums)} numbers"})
        if not nums_ok:
            errors.append(f"OCR detected missing original numbers: {', '.join(missing_nums[:5])}")

        month_word = expected_month.split()[0].lower()
        month_ok = month_word in gen_text.lower()
        checks.append({"name": "ocr_month_verified", "passed": month_ok, "detail": expected_month})
        if not month_ok:
            errors.append(f"OCR could not verify month '{expected_month}' in generated image.")

        if slot_region:
            slot_ok = str(expected_slots) in gen_text
            checks.append({"name": "ocr_slots_verified", "passed": slot_ok, "detail": f"{expected_slots} slots"})
            if not slot_ok:
                errors.append(f"OCR could not verify booked slots '{expected_slots}' in generated image.")

    return {
        "passed": len(errors) == 0,
        "preservation_score": round(preserved_ratio * 100, 2),
        "ocr_engine": gen_ocr.get("engine", "none"),
        "checks": checks,
        "errors": errors,
    }


def generate_poster_variation(
    original_path: Path,
    output_path: Path,
    theme: Dict[str, Any],
    month_region: Optional[Dict[str, Any]],
    slot_region: Optional[Dict[str, Any]],
    protected_regions: Optional[List[Dict[str, Any]]],
    background_mask_mode: str,
    campaign_month_text: str,
    booked_slots: int,
    slot_display_text: str,
    original_ocr: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Generate one themed variation by replacing only the background and the
    approved dynamic text regions (month & optional booked slots), then validate it.
    """
    orig_bgr = cv2.imread(str(original_path))
    if orig_bgr is None:
        raise ValueError(f"Could not read original poster at {original_path}")

    h, w = orig_bgr.shape[:2]
    bg_mask = _build_background_mask(
        orig_bgr=orig_bgr,
        month_region=month_region,
        slot_region=slot_region,
        protected_regions=protected_regions,
        mode=background_mask_mode or "border_color",
    )

    themed_bg_pil = _render_themed_background(
        width=w,
        height=h,
        primary_hex=theme["primary_color"],
        secondary_hex=theme["secondary_color"],
        accent_hex=theme["accent_color"],
        pattern_style=theme.get("pattern_style", "geometric_grid"),
    )
    themed_bg_bgr = cv2.cvtColor(np.array(themed_bg_pil), cv2.COLOR_RGB2BGR).astype(np.float32)

    # Preserve original radial lighting / vignette in the recolored background
    orig_gray = cv2.cvtColor(orig_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    bg_pixels = orig_gray[bg_mask > 0.5]
    mean_l = float(np.mean(bg_pixels)) if bg_pixels.size > 0 else 60.0
    light_scale = np.clip(0.55 + 0.45 * (orig_gray / max(mean_l, 15.0)), 0.4, 1.35)[..., None]
    lit_themed_bgr = np.clip(themed_bg_bgr * light_scale, 0, 255)

    # Composite: new lit themed background where mask == 1, original poster pixels where mask == 0
    mask_3 = bg_mask[..., None]
    composited_bgr = (lit_themed_bgr * mask_3 + orig_bgr.astype(np.float32) * (1.0 - mask_3)).astype(
        np.uint8
    )

    composited_pil = Image.fromarray(cv2.cvtColor(composited_bgr, cv2.COLOR_BGR2RGB))

    # Draw dynamic month and optional booked slots only inside their designated regions
    if month_region:
        _draw_dynamic_text_region(
            composited_pil,
            month_region,
            campaign_month_text,
            theme_accent_hex=theme["accent_color"],
            theme_primary_hex=theme["primary_color"],
        )
    if slot_region:
        _draw_dynamic_text_region(
            composited_pil,
            slot_region,
            slot_display_text,
            theme_accent_hex=theme["accent_color"],
            theme_primary_hex=theme["primary_color"],
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    composited_pil.save(str(output_path), format="PNG", optimize=True)

    if not month_region:
        return {
            "width": w,
            "height": h,
            "validation_status": "needs_manual_review",
            "validation_report": {
                "passed": False,
                "preservation_score": 100.0,
                "checks": [],
                "errors": [
                    "Month region is not marked on this template. "
                    "Background colour variations were generated, but please mark the Month area in the Smart Poster Template Editor."
                ],
            },
        }

    report = validate_generated_poster(
        original_path=original_path,
        generated_path=output_path,
        bg_mask=bg_mask,
        month_region=month_region,
        slot_region=slot_region,
        protected_regions=protected_regions,
        expected_month=campaign_month_text,
        expected_slots=booked_slots,
        original_ocr=original_ocr,
    )

    return {
        "width": w,
        "height": h,
        "validation_status": "passed" if report["passed"] else "failed",
        "validation_report": report,
    }


def create_sample_chit_poster(dest_path: Path) -> Tuple[Dict[str, Any], Dict[str, Any], List[Dict[str, Any]]]:
    """
    Generate a realistic sample chit-fund poster PNG for onboarding/testing,
    returning (month_region, slot_region, protected_regions).
    """
    w, h = 1080, 1350
    img = Image.new("RGB", (w, h), (242, 244, 248))
    draw = ImageDraw.Draw(img)

    # Company header card (locked)
    draw.rounded_rectangle([70, 60, w - 70, 230], radius=22, fill=(15, 43, 91))
    # Logo circle
    draw.ellipse([105, 95, 205, 195], fill=(212, 175, 55), outline=(255, 255, 255), width=4)
    draw.text((134, 126), "SL", font=_load_font(38), fill=(15, 43, 91))
    draw.text((235, 98), "SRI LAKSHMI CHIT FUNDS", font=_load_font(40), fill=(255, 255, 255))
    draw.text((235, 155), "Regd. Monthly Chit Schemes  •  Est. 2012", font=_load_font(24, bold=False), fill=(226, 232, 240))

    # Dynamic Month badge
    month_region = {
        "x": 210,
        "y": 265,
        "w": 660,
        "h": 84,
        "font_size": 40,
        "font_color": "#FFFFFF",
        "bg_color": "auto",
        "align": "center",
        "original_text": "December 2026",
    }
    draw.rounded_rectangle(
        [month_region["x"], month_region["y"], month_region["x"] + month_region["w"], month_region["y"] + month_region["h"]],
        radius=14,
        fill=(15, 43, 91),
    )
    draw.text((385, 286), "December 2026", font=_load_font(40), fill=(255, 255, 255))

    # Chit Scheme Table Card (locked)
    draw.rounded_rectangle([70, 385, w - 70, 880], radius=24, fill=(255, 255, 255), outline=(203, 213, 225), width=3)
    draw.rounded_rectangle([70, 385, w - 70, 465], radius=24, fill=(6, 95, 70))
    draw.text((120, 408), "CHIT VALUE", font=_load_font(28), fill=(255, 255, 255))
    draw.text((430, 408), "DURATION", font=_load_font(28), fill=(255, 255, 255))
    draw.text((710, 408), "MONTHLY DUE", font=_load_font(28), fill=(255, 255, 255))

    rows = [
        ("Rs. 1,00,000", "20 Months", "Rs. 5,000"),
        ("Rs. 2,00,000", "20 Months", "Rs. 10,000"),
        ("Rs. 5,00,000", "25 Months", "Rs. 20,000"),
        ("Rs. 10,00,000", "25 Months", "Rs. 40,000"),
    ]
    for idx, (val, dur, due) in enumerate(rows):
        ry = 495 + idx * 92
        if idx % 2 == 1:
            draw.rectangle([90, ry - 12, w - 90, ry + 62], fill=(248, 250, 252))
        draw.text((120, ry + 6), val, font=_load_font(30), fill=(15, 23, 42))
        draw.text((430, ry + 6), dur, font=_load_font(28, bold=False), fill=(51, 65, 85))
        draw.text((710, ry + 6), due, font=_load_font(30), fill=(6, 95, 70))

    # Dynamic Booked Slots badge
    slot_region = {
        "x": 240,
        "y": 920,
        "w": 600,
        "h": 88,
        "font_size": 38,
        "font_color": "#FFFFFF",
        "bg_color": "auto",
        "align": "center",
        "original_text": "6 Slots Booked",
    }
    draw.rounded_rectangle(
        [slot_region["x"], slot_region["y"], slot_region["x"] + slot_region["w"], slot_region["y"] + slot_region["h"]],
        radius=14,
        fill=(6, 95, 70),
    )
    draw.text((390, 944), "6 Slots Booked", font=_load_font(38), fill=(255, 255, 255))

    # Contact & Footer card (locked)
    draw.rounded_rectangle([70, 1050, w - 70, 1280], radius=22, fill=(15, 23, 42))
    draw.text((120, 1085), "Call / WhatsApp: +91 98765 43210  |  +91 91234 56789", font=_load_font(30), fill=(255, 255, 255))
    draw.text((120, 1145), "124 Anna Salai, Chennai - 600002  •  100% Transparent Auction", font=_load_font(24, bold=False), fill=(203, 213, 225))
    draw.text((120, 1200), "Limited Seats Per Batch  •  Prompt Payout Guarantee", font=_load_font(24), fill=(212, 175, 55))

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(dest_path), format="PNG")

    protected_regions = [
        {"name": "Company Header & Logo", "x": 70, "y": 60, "w": w - 140, "h": 170},
        {"name": "Chit Scheme Table", "x": 70, "y": 385, "w": w - 140, "h": 495},
        {"name": "Contact & Footer", "x": 70, "y": 1050, "w": w - 140, "h": 230},
    ]
    return month_region, slot_region, protected_regions
