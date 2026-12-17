"""API routes for ChitPoster AI."""

import io
import shutil
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse, StreamingResponse
from PIL import Image
from sqlalchemy.orm import Session

from app.config import BACKUPS_DIR, GENERATED_DIR, ORIGINALS_DIR
from app.database import get_db
from app.models import (
    AIConfigurations,
    AdminUsers,
    AuditLogs,
    AutomationSchedules,
    CampaignSettings,
    ColourThemes,
    GeneratedPosters,
    OriginalPosterAssets,
    PosterTemplates,
    SlotConfigurations,
    WhatsAppConfigurations,
    WhatsAppDeliveryLogs,
)
from app.schemas import (
    AIConfigUpdate,
    AutomationSettingsUpdate,
    CampaignSettingsUpdate,
    LoginRequest,
    SlotSettingsUpdate,
    TemplateRegionsUpdate,
    ThemeUpdate,
    WhatsAppConfigUpdate,
    WhatsAppTestRequest,
)
from app.security import create_access_token, encrypt_secret, get_current_admin, verify_password
from app.services.automation_service import run_daily_workflow, sync_scheduler_job
from app.services.date_slots import get_campaign_date_context
from app.services.image_engine import (
    compute_sha256,
    create_sample_chit_poster,
    extract_ocr_snapshot,
    generate_poster_variation,
)
from app.services.whatsapp_service import send_poster_to_owner, send_test_whatsapp_message

router = APIRouter(prefix="/api")

ALLOWED_IMAGE_TYPES = {"image/png", "image/jpeg", "image/jpg", "image/webp"}


def _serialize_template(t: PosterTemplates) -> Dict[str, Any]:
    asset = t.original_asset
    return {
        "id": t.id,
        "name": t.name,
        "description": t.description,
        "is_active": t.is_active,
        "background_mask_mode": t.background_mask_mode,
        "month_region": t.month_region,
        "slot_region": t.slot_region,
        "protected_regions": t.protected_regions or [],
        "created_at": t.created_at.isoformat() if t.created_at else None,
        "updated_at": t.updated_at.isoformat() if t.updated_at else None,
        "asset": {
            "id": asset.id,
            "filename": asset.filename,
            "width": asset.width,
            "height": asset.height,
            "file_size": asset.file_size,
            "sha256_hash": asset.sha256_hash,
            "ocr_snapshot": asset.ocr_snapshot,
            "image_url": f"/api/files/original/{asset.id}",
        }
        if asset
        else None,
    }


def _serialize_poster(p: GeneratedPosters) -> Dict[str, Any]:
    latest_log = None
    if p.delivery_logs:
        latest_log = sorted(p.delivery_logs, key=lambda l: l.sent_at or datetime.min.replace(tzinfo=timezone.utc), reverse=True)[0]
    return {
        "id": p.id,
        "template_id": p.template_id,
        "theme_id": p.theme_id,
        "theme": {
            "id": p.theme.id,
            "name": p.theme.name,
            "primary_color": p.theme.primary_color,
            "secondary_color": p.theme.secondary_color,
            "accent_color": p.theme.accent_color,
            "pattern_style": p.theme.pattern_style,
        }
        if p.theme
        else None,
        "run_date": p.run_date,
        "campaign_type": p.campaign_type,
        "campaign_month": p.campaign_month,
        "booked_slots": p.booked_slots,
        "variation_number": p.variation_number,
        "width": p.width,
        "height": p.height,
        "validation_status": p.validation_status,
        "validation_report": p.validation_report,
        "approval_status": p.approval_status,
        "image_url": f"/api/files/generated/{p.id}?v={int(p.created_at.timestamp()) if p.created_at else 1}",
        "delivery": {
            "id": latest_log.id,
            "status": latest_log.status,
            "message_id": latest_log.message_id,
            "error_message": latest_log.error_message,
            "sent_at": latest_log.sent_at.isoformat() if latest_log.sent_at else None,
        }
        if latest_log
        else None,
        "created_at": p.created_at.isoformat() if p.created_at else None,
    }


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
@router.post("/auth/login")
def login(req: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(AdminUsers).filter(AdminUsers.username == req.username).first()
    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password")
    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    token = create_access_token(user.id, user.username)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": user.id, "username": user.username, "full_name": user.full_name, "role": user.role},
    }


@router.get("/auth/me")
def me(admin: AdminUsers = Depends(get_current_admin)):
    return {"id": admin.id, "username": admin.username, "full_name": admin.full_name, "role": admin.role}


# ---------------------------------------------------------------------------
# Dashboard Overview
# ---------------------------------------------------------------------------
def _get_latest_todays_posters(db: Session, run_date_str: str) -> List[GeneratedPosters]:
    """Return the latest poster for each (template_id, campaign_type, variation_number) on run_date_str."""
    all_today = (
        db.query(GeneratedPosters)
        .filter(GeneratedPosters.run_date == run_date_str)
        .order_by(GeneratedPosters.created_at.desc(), GeneratedPosters.id.desc())
        .all()
    )
    seen = set()
    latest: List[GeneratedPosters] = []
    for p in all_today:
        key = (p.template_id, p.campaign_type, p.variation_number)
        if key not in seen:
            seen.add(key)
            latest.append(p)
    latest.sort(key=lambda p: (p.template_id, p.campaign_type, p.variation_number))
    return latest


@router.get("/dashboard")
def get_dashboard(db: Session = Depends(get_db), admin: AdminUsers = Depends(get_current_admin)):
    campaign = db.query(CampaignSettings).first()
    schedule = db.query(AutomationSchedules).first()
    wa = db.query(WhatsAppConfigurations).first()
    ctx = get_campaign_date_context(db=db, tz_name=campaign.timezone if campaign else "Asia/Kolkata")

    active_template = (
        db.query(PosterTemplates)
        .filter(PosterTemplates.is_active.is_(True))
        .order_by(PosterTemplates.updated_at.desc())
        .first()
    )
    todays_posters = _get_latest_todays_posters(db, ctx.run_date_str)

    return {
        "current_date_ist": ctx.run_date_str,
        "current_time_ist": ctx.now_ist.strftime("%I:%M %p IST"),
        "current_campaign_month": ctx.current_month_label,
        "next_campaign_month": ctx.next_month_label,
        "booked_slots": ctx.booked_slots,
        "slot_display_text": ctx.slot_display_text,
        "days_in_month": ctx.days_in_month,
        "is_leap_year": ctx.is_leap_year,
        "demo_mode": campaign.demo_mode if campaign else True,
        "active_template": _serialize_template(active_template) if active_template else None,
        "todays_posters": [_serialize_poster(p) for p in todays_posters],
        "whatsapp_status": {
            "is_configured": bool(wa and wa.is_configured),
            "owner_whatsapp_number": wa.owner_whatsapp_number if wa else "",
            "last_verified_at": wa.last_verified_at.isoformat() if wa and wa.last_verified_at else None,
        },
        "automation": {
            "is_enabled": schedule.is_enabled if schedule else False,
            "delivery_time": schedule.delivery_time if schedule else "08:00",
            "timezone": schedule.timezone if schedule else "Asia/Kolkata",
            "last_run_at": schedule.last_run_at.isoformat() if schedule and schedule.last_run_at else None,
            "last_run_status": schedule.last_run_status if schedule else "never",
            "next_run_at": schedule.next_run_at.isoformat() if schedule and schedule.next_run_at else None,
        },
    }


# ---------------------------------------------------------------------------
# Original Poster Management & Smart Template Editor
# ---------------------------------------------------------------------------
@router.get("/templates")
def list_templates(db: Session = Depends(get_db), admin: AdminUsers = Depends(get_current_admin)):
    templates = db.query(PosterTemplates).order_by(PosterTemplates.created_at.desc()).all()
    return [_serialize_template(t) for t in templates]


@router.post("/templates/upload")
def upload_original_poster(
    file: UploadFile = File(...),
    name: str = Form("Monthly Chit Poster"),
    description: str = Form(""),
    db: Session = Depends(get_db),
    admin: AdminUsers = Depends(get_current_admin),
):
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(status_code=400, detail="Only PNG, JPEG, and WEBP images are allowed.")

    ext = Path(file.filename or "poster.png").suffix.lower() or ".png"
    unique_name = f"orig_{uuid.uuid4().hex[:12]}{ext}"
    orig_path = ORIGINALS_DIR / unique_name
    backup_path = BACKUPS_DIR / unique_name

    content = file.file.read()
    if len(content) > 15 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image file exceeds 15MB limit.")

    orig_path.write_bytes(content)
    try:
        with Image.open(orig_path) as im:
            im.verify()
        with Image.open(orig_path) as im:
            width, height = im.size
    except Exception:
        orig_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="Uploaded file is not a valid image.")

    shutil.copy2(orig_path, backup_path)
    sha256 = compute_sha256(orig_path)
    ocr_snapshot = extract_ocr_snapshot(orig_path)

    asset = OriginalPosterAssets(
        filename=file.filename or unique_name,
        file_path=str(orig_path),
        backup_path=str(backup_path),
        width=width,
        height=height,
        file_size=len(content),
        sha256_hash=sha256,
        mime_type=file.content_type or "image/png",
        ocr_snapshot=ocr_snapshot,
    )
    db.add(asset)
    db.flush()

    # Keep existing active templates active so multiple posters (3-4+) can run together
    template = PosterTemplates(
        name=name,
        description=description,
        is_active=True,
        original_asset_id=asset.id,
        background_mask_mode="border_color",
    )
    db.add(template)
    db.add(AuditLogs(actor=admin.username, action="upload_original_poster", details={"filename": asset.filename, "sha256": sha256}))
    db.commit()
    db.refresh(template)
    return _serialize_template(template)


@router.post("/templates/create-sample")
def create_sample_template(db: Session = Depends(get_db), admin: AdminUsers = Depends(get_current_admin)):
    """Create a realistic sample chit poster template for immediate testing."""
    unique_name = f"sample_{uuid.uuid4().hex[:8]}.png"
    orig_path = ORIGINALS_DIR / unique_name
    backup_path = BACKUPS_DIR / unique_name

    month_reg, slot_reg, protected_regs = create_sample_chit_poster(orig_path)
    shutil.copy2(orig_path, backup_path)
    with Image.open(orig_path) as im:
        width, height = im.size

    asset = OriginalPosterAssets(
        filename="sample_chit_poster.png",
        file_path=str(orig_path),
        backup_path=str(backup_path),
        width=width,
        height=height,
        file_size=orig_path.stat().st_size,
        sha256_hash=compute_sha256(orig_path),
        mime_type="image/png",
        ocr_snapshot=extract_ocr_snapshot(orig_path),
    )
    db.add(asset)
    db.flush()

    db.query(PosterTemplates).update({PosterTemplates.is_active: False})
    template = PosterTemplates(
        name="Sri Lakshmi Chit Funds (Sample)",
        description="Sample chit advertisement with pre-marked month, slot, and locked content regions.",
        is_active=True,
        original_asset_id=asset.id,
        month_region=month_reg,
        slot_region=slot_reg,
        protected_regions=protected_regs,
        background_mask_mode="outer_frame",
    )
    db.add(template)
    db.commit()
    db.refresh(template)
    return _serialize_template(template)


@router.put("/templates/{template_id}/regions")
def update_template_regions(
    template_id: int,
    payload: TemplateRegionsUpdate,
    db: Session = Depends(get_db),
    admin: AdminUsers = Depends(get_current_admin),
):
    template = db.query(PosterTemplates).filter(PosterTemplates.id == template_id).first()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")

    if payload.name is not None:
        template.name = payload.name
    if payload.description is not None:
        template.description = payload.description
    if payload.background_mask_mode is not None:
        template.background_mask_mode = payload.background_mask_mode
    if payload.month_region is not None:
        template.month_region = payload.month_region.model_dump()
    if payload.slot_region is not None:
        template.slot_region = payload.slot_region.model_dump()
    if payload.protected_regions is not None:
        template.protected_regions = [r.model_dump() for r in payload.protected_regions]

    db.add(AuditLogs(actor=admin.username, action="update_template_regions", details={"template_id": template_id}))
    db.commit()
    db.refresh(template)
    return _serialize_template(template)


@router.post("/templates/{template_id}/activate")
def activate_template(template_id: int, db: Session = Depends(get_db), admin: AdminUsers = Depends(get_current_admin)):
    template = db.query(PosterTemplates).filter(PosterTemplates.id == template_id).first()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    template.is_active = True
    db.commit()
    db.refresh(template)
    return _serialize_template(template)


@router.post("/templates/{template_id}/deactivate")
def deactivate_template(template_id: int, db: Session = Depends(get_db), admin: AdminUsers = Depends(get_current_admin)):
    template = db.query(PosterTemplates).filter(PosterTemplates.id == template_id).first()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    template.is_active = False
    db.commit()
    db.refresh(template)
    return _serialize_template(template)


@router.delete("/templates/{template_id}")
def delete_template(template_id: int, db: Session = Depends(get_db), admin: AdminUsers = Depends(get_current_admin)):
    template = db.query(PosterTemplates).filter(PosterTemplates.id == template_id).first()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")

    # Delete generated posters & their files for this template
    gen_posters = db.query(GeneratedPosters).filter(GeneratedPosters.template_id == template_id).all()
    for gp in gen_posters:
        db.query(WhatsAppDeliveryLogs).filter(WhatsAppDeliveryLogs.generated_poster_id == gp.id).delete()
        if gp.file_path:
            Path(gp.file_path).unlink(missing_ok=True)
        db.delete(gp)

    asset = template.original_asset
    db.delete(template)
    db.flush()

    if asset:
        remaining = db.query(PosterTemplates).filter(PosterTemplates.original_asset_id == asset.id).count()
        if remaining == 0:
            if asset.file_path:
                Path(asset.file_path).unlink(missing_ok=True)
            if asset.backup_path:
                Path(asset.backup_path).unlink(missing_ok=True)
            db.delete(asset)

    db.add(AuditLogs(actor=admin.username, action="delete_template", details={"template_id": template_id}))
    db.commit()
    return {"status": "deleted", "id": template_id}


# ---------------------------------------------------------------------------
# Poster Studio
# ---------------------------------------------------------------------------
@router.get("/posters/today")
def get_todays_posters(db: Session = Depends(get_db), admin: AdminUsers = Depends(get_current_admin)):
    campaign = db.query(CampaignSettings).first()
    ctx = get_campaign_date_context(db=db, tz_name=campaign.timezone if campaign else "Asia/Kolkata")
    posters = _get_latest_todays_posters(db, ctx.run_date_str)
    return {"run_date": ctx.run_date_str, "posters": [_serialize_poster(p) for p in posters]}


@router.post("/posters/generate")
def generate_todays_posters(
    force: bool = True,
    send_whatsapp: bool = False,
    db: Session = Depends(get_db),
    admin: AdminUsers = Depends(get_current_admin),
):
    result = run_daily_workflow(
        db=db,
        triggered_by=admin.username,
        force_regenerate=force,
        send_whatsapp=send_whatsapp,
    )
    if result.get("status") == "failed":
        raise HTTPException(status_code=400, detail=result.get("error", "Generation failed"))
    return result


@router.post("/posters/{poster_id}/regenerate")
def regenerate_single_poster(poster_id: int, db: Session = Depends(get_db), admin: AdminUsers = Depends(get_current_admin)):
    poster = db.query(GeneratedPosters).filter(GeneratedPosters.id == poster_id).first()
    if not poster or not poster.template or not poster.template.original_asset or not poster.theme:
        raise HTTPException(status_code=404, detail="Poster or template not found")

    campaign = db.query(CampaignSettings).first()
    ctx = get_campaign_date_context(db=db, tz_name=campaign.timezone if campaign else "Asia/Kolkata")
    out_path = Path(poster.file_path)
    theme_dict = {
        "primary_color": poster.theme.primary_color,
        "secondary_color": poster.theme.secondary_color,
        "accent_color": poster.theme.accent_color,
        "text_color": poster.theme.text_color,
        "pattern_style": poster.theme.pattern_style,
    }
    res = generate_poster_variation(
        original_path=Path(poster.template.original_asset.file_path),
        output_path=out_path,
        theme=theme_dict,
        month_region=poster.template.month_region,
        slot_region=poster.template.slot_region,
        protected_regions=poster.template.protected_regions or [],
        background_mask_mode=poster.template.background_mask_mode or "outer_frame",
        campaign_month_text=poster.campaign_month,
        booked_slots=ctx.booked_slots,
        slot_display_text=ctx.slot_display_text,
        original_ocr=poster.template.original_asset.ocr_snapshot,
    )
    poster.validation_status = res["validation_status"]
    poster.validation_report = res["validation_report"]
    poster.created_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(poster)
    return _serialize_poster(poster)


@router.post("/posters/{poster_id}/approve")
def approve_poster(poster_id: int, db: Session = Depends(get_db), admin: AdminUsers = Depends(get_current_admin)):
    poster = db.query(GeneratedPosters).filter(GeneratedPosters.id == poster_id).first()
    if not poster:
        raise HTTPException(status_code=404, detail="Poster not found")
    poster.approval_status = "approved"
    db.commit()
    return _serialize_poster(poster)


@router.post("/posters/{poster_id}/reject")
def reject_poster(poster_id: int, db: Session = Depends(get_db), admin: AdminUsers = Depends(get_current_admin)):
    poster = db.query(GeneratedPosters).filter(GeneratedPosters.id == poster_id).first()
    if not poster:
        raise HTTPException(status_code=404, detail="Poster not found")
    poster.approval_status = "rejected"
    db.commit()
    return _serialize_poster(poster)


@router.post("/posters/{poster_id}/send-whatsapp")
def send_single_poster_whatsapp(poster_id: int, db: Session = Depends(get_db), admin: AdminUsers = Depends(get_current_admin)):
    poster = db.query(GeneratedPosters).filter(GeneratedPosters.id == poster_id).first()
    if not poster:
        raise HTTPException(status_code=404, detail="Poster not found")
    log = send_poster_to_owner(db, poster, force_retry=True)
    return {"poster_id": poster_id, "status": log.status, "message_id": log.message_id, "error": log.error_message}


@router.post("/posters/send-all-whatsapp")
def send_all_todays_whatsapp(db: Session = Depends(get_db), admin: AdminUsers = Depends(get_current_admin)):
    campaign = db.query(CampaignSettings).first()
    ctx = get_campaign_date_context(db=db, tz_name=campaign.timezone if campaign else "Asia/Kolkata")
    posters = [
        p
        for p in _get_latest_todays_posters(db, ctx.run_date_str)
        if p.validation_status == "passed" and p.approval_status != "rejected"
    ]
    if not posters:
        raise HTTPException(status_code=400, detail="No validated posters available for today.")
    results = []
    for p in posters:
        log = send_poster_to_owner(db, p)
        results.append({"poster_id": p.id, "variation": p.variation_number, "status": log.status, "message_id": log.message_id, "error": log.error_message})
    return {"sent_count": len(results), "results": results}


@router.get("/posters/download-all")
def download_all_todays_posters(db: Session = Depends(get_db), admin: AdminUsers = Depends(get_current_admin)):
    campaign = db.query(CampaignSettings).first()
    ctx = get_campaign_date_context(db=db, tz_name=campaign.timezone if campaign else "Asia/Kolkata")
    posters = _get_latest_todays_posters(db, ctx.run_date_str)
    if not posters:
        raise HTTPException(status_code=404, detail="No generated posters found for today.")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in posters:
            fp = Path(p.file_path)
            if fp.exists():
                zf.write(fp, arcname=f"ChitPoster_{p.run_date}_tpl{p.template_id}_v{p.variation_number}_{p.campaign_month.replace(' ', '_')}.png")
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="ChitPosters_{ctx.run_date_str}.zip"'},
    )


@router.get("/posters/{poster_id}/download")
def download_single_poster(poster_id: int, db: Session = Depends(get_db), admin: AdminUsers = Depends(get_current_admin)):
    poster = db.query(GeneratedPosters).filter(GeneratedPosters.id == poster_id).first()
    if not poster or not Path(poster.file_path).exists():
        raise HTTPException(status_code=404, detail="Poster image not found")
    return FileResponse(
        poster.file_path,
        media_type="image/png",
        filename=f"ChitPoster_{poster.run_date}_v{poster.variation_number}.png",
    )


# ---------------------------------------------------------------------------
# Colour Themes
# ---------------------------------------------------------------------------
@router.get("/themes")
def list_themes(db: Session = Depends(get_db), admin: AdminUsers = Depends(get_current_admin)):
    themes = db.query(ColourThemes).order_by(ColourThemes.display_order.asc()).all()
    return [
        {
            "id": t.id,
            "name": t.name,
            "display_order": t.display_order,
            "primary_color": t.primary_color,
            "secondary_color": t.secondary_color,
            "accent_color": t.accent_color,
            "text_color": t.text_color,
            "pattern_style": t.pattern_style,
            "is_active": t.is_active,
        }
        for t in themes
    ]


@router.put("/themes/{theme_id}")
def update_theme(theme_id: int, payload: ThemeUpdate, db: Session = Depends(get_db), admin: AdminUsers = Depends(get_current_admin)):
    theme = db.query(ColourThemes).filter(ColourThemes.id == theme_id).first()
    if not theme:
        raise HTTPException(status_code=404, detail="Theme not found")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(theme, field, val)
    db.commit()
    db.refresh(theme)
    return {
        "id": theme.id,
        "name": theme.name,
        "display_order": theme.display_order,
        "primary_color": theme.primary_color,
        "secondary_color": theme.secondary_color,
        "accent_color": theme.accent_color,
        "text_color": theme.text_color,
        "pattern_style": theme.pattern_style,
        "is_active": theme.is_active,
    }


# ---------------------------------------------------------------------------
# Settings (Campaign, Slots, Automation, WhatsApp)
# ---------------------------------------------------------------------------
@router.get("/settings")
def get_all_settings(db: Session = Depends(get_db), admin: AdminUsers = Depends(get_current_admin)):
    campaign = db.query(CampaignSettings).first()
    slots = db.query(SlotConfigurations).order_by(SlotConfigurations.min_day.asc()).all()
    schedule = db.query(AutomationSchedules).first()
    wa = db.query(WhatsAppConfigurations).first()
    ai_cfg = db.query(AIConfigurations).first()
    return {
        "ai": {
            "provider": ai_cfg.provider if ai_cfg else "opencv_local",
            "model_name": ai_cfg.model_name if ai_cfg else "gemini-2.0-flash-exp-image-generation",
            "has_api_key": bool(ai_cfg and ai_cfg.api_key_encrypted),
            "is_configured": bool(ai_cfg and ai_cfg.is_configured),
        },
        "campaign": {
            "enable_current_month": campaign.enable_current_month if campaign else True,
            "enable_next_month": campaign.enable_next_month if campaign else False,
            "timezone": campaign.timezone if campaign else "Asia/Kolkata",
            "require_manual_approval": campaign.require_manual_approval if campaign else False,
            "demo_mode": campaign.demo_mode if campaign else True,
        },
        "slots": [
            {
                "id": s.id,
                "name": s.name,
                "min_day": s.min_day,
                "max_day": s.max_day,
                "booked_slots": s.booked_slots,
                "display_format": s.display_format,
                "is_active": s.is_active,
            }
            for s in slots
        ],
        "automation": {
            "is_enabled": schedule.is_enabled if schedule else False,
            "delivery_time": schedule.delivery_time if schedule else "08:00",
            "timezone": schedule.timezone if schedule else "Asia/Kolkata",
            "last_run_at": schedule.last_run_at.isoformat() if schedule and schedule.last_run_at else None,
            "last_run_status": schedule.last_run_status if schedule else "never",
            "next_run_at": schedule.next_run_at.isoformat() if schedule and schedule.next_run_at else None,
        },
        "whatsapp": {
            "phone_number_id": wa.phone_number_id if wa else "",
            "business_account_id": wa.business_account_id if wa else "",
            "has_access_token": bool(wa and wa.access_token_encrypted),
            "owner_whatsapp_number": wa.owner_whatsapp_number if wa else "",
            "use_template_fallback": wa.use_template_fallback if wa else True,
            "template_name": wa.template_name if wa else "chit_daily_poster",
            "is_configured": bool(wa and wa.is_configured),
        },
    }


@router.put("/settings/campaign")
def update_campaign_settings(payload: CampaignSettingsUpdate, db: Session = Depends(get_db), admin: AdminUsers = Depends(get_current_admin)):
    campaign = db.query(CampaignSettings).first()
    if not campaign:
        campaign = CampaignSettings()
        db.add(campaign)
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(campaign, field, val)
    db.commit()
    return {"status": "updated"}


@router.put("/settings/slots")
def update_slot_settings(payload: SlotSettingsUpdate, db: Session = Depends(get_db), admin: AdminUsers = Depends(get_current_admin)):
    db.query(SlotConfigurations).delete()
    for item in payload.rules:
        db.add(
            SlotConfigurations(
                name=item.name,
                min_day=item.min_day,
                max_day=item.max_day,
                booked_slots=item.booked_slots,
                display_format=item.display_format,
                is_active=item.is_active,
            )
        )
    db.commit()
    return {"status": "updated", "count": len(payload.rules)}


@router.put("/settings/automation")
def update_automation_settings(payload: AutomationSettingsUpdate, db: Session = Depends(get_db), admin: AdminUsers = Depends(get_current_admin)):
    schedule = db.query(AutomationSchedules).first()
    if not schedule:
        schedule = AutomationSchedules()
        db.add(schedule)
    schedule.is_enabled = payload.is_enabled
    schedule.delivery_time = payload.delivery_time
    schedule.timezone = payload.timezone
    db.commit()
    db.refresh(schedule)
    sync_scheduler_job(schedule)
    db.refresh(schedule)
    return {
        "is_enabled": schedule.is_enabled,
        "delivery_time": schedule.delivery_time,
        "timezone": schedule.timezone,
        "next_run_at": schedule.next_run_at.isoformat() if schedule.next_run_at else None,
    }


@router.put("/settings/ai")
def update_ai_settings(payload: AIConfigUpdate, db: Session = Depends(get_db), admin: AdminUsers = Depends(get_current_admin)):
    ai_cfg = db.query(AIConfigurations).first()
    if not ai_cfg:
        ai_cfg = AIConfigurations()
        db.add(ai_cfg)
    ai_cfg.provider = payload.provider
    if payload.model_name is not None:
        ai_cfg.model_name = payload.model_name.strip()
    if payload.api_key:
        ai_cfg.api_key_encrypted = encrypt_secret(payload.api_key.strip())
    ai_cfg.is_configured = bool(ai_cfg.provider in ("gemini", "openai") and ai_cfg.api_key_encrypted)
    db.add(AuditLogs(actor=admin.username, action="update_ai_settings", details={"provider": ai_cfg.provider, "is_configured": ai_cfg.is_configured}))
    db.commit()
    return {"status": "updated", "provider": ai_cfg.provider, "is_configured": ai_cfg.is_configured}


@router.put("/whatsapp/config")
def update_whatsapp_config(payload: WhatsAppConfigUpdate, db: Session = Depends(get_db), admin: AdminUsers = Depends(get_current_admin)):
    wa = db.query(WhatsAppConfigurations).first()
    if not wa:
        wa = WhatsAppConfigurations()
        db.add(wa)
    if payload.phone_number_id is not None:
        wa.phone_number_id = payload.phone_number_id.strip()
    if payload.business_account_id is not None:
        wa.business_account_id = payload.business_account_id.strip()
    if payload.access_token:
        wa.access_token_encrypted = encrypt_secret(payload.access_token.strip())
    if payload.owner_whatsapp_number is not None:
        wa.owner_whatsapp_number = payload.owner_whatsapp_number.strip()
    if payload.use_template_fallback is not None:
        wa.use_template_fallback = payload.use_template_fallback
    if payload.template_name is not None:
        wa.template_name = payload.template_name.strip()

    wa.is_configured = bool(wa.owner_whatsapp_number and (wa.phone_number_id and wa.access_token_encrypted))
    db.add(AuditLogs(actor=admin.username, action="update_whatsapp_config", details={"is_configured": wa.is_configured}))
    db.commit()
    return {"status": "updated", "is_configured": wa.is_configured}


@router.post("/whatsapp/test")
def test_whatsapp(payload: WhatsAppTestRequest, db: Session = Depends(get_db), admin: AdminUsers = Depends(get_current_admin)):
    return send_test_whatsapp_message(db, recipient_override=payload.recipient_number)


@router.get("/whatsapp/logs")
def get_whatsapp_logs(db: Session = Depends(get_db), admin: AdminUsers = Depends(get_current_admin)):
    logs = db.query(WhatsAppDeliveryLogs).order_by(WhatsAppDeliveryLogs.sent_at.desc()).limit(100).all()
    return [
        {
            "id": l.id,
            "generated_poster_id": l.generated_poster_id,
            "run_date": l.run_date,
            "recipient_number": l.recipient_number,
            "message_id": l.message_id,
            "status": l.status,
            "caption": l.caption,
            "error_message": l.error_message,
            "retry_count": l.retry_count,
            "is_test": l.is_test,
            "sent_at": l.sent_at.isoformat() if l.sent_at else None,
        }
        for l in logs
    ]


@router.post("/whatsapp/webhook")
async def whatsapp_webhook(request: Request, db: Session = Depends(get_db)):
    """Receive Meta WhatsApp Cloud API delivery status callbacks (sent, delivered, read, failed)."""
    body = await request.json()
    for entry in body.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for st in value.get("statuses", []):
                msg_id = st.get("id")
                new_status = st.get("status")
                if msg_id and new_status:
                    log = db.query(WhatsAppDeliveryLogs).filter(WhatsAppDeliveryLogs.message_id == msg_id).first()
                    if log:
                        log.status = new_status
                        if st.get("errors"):
                            log.error_message = str(st["errors"])
                        db.commit()
    return {"received": True}


# ---------------------------------------------------------------------------
# History
# ---------------------------------------------------------------------------
@router.get("/history")
def get_history(limit: int = 50, db: Session = Depends(get_db), admin: AdminUsers = Depends(get_current_admin)):
    posters = (
        db.query(GeneratedPosters)
        .order_by(GeneratedPosters.run_date.desc(), GeneratedPosters.variation_number.asc())
        .limit(limit)
        .all()
    )
    return [_serialize_poster(p) for p in posters]


# ---------------------------------------------------------------------------
# Image Asset Serving
# ---------------------------------------------------------------------------
@router.get("/files/original/{asset_id}")
def serve_original_image(asset_id: int, db: Session = Depends(get_db)):
    asset = db.query(OriginalPosterAssets).filter(OriginalPosterAssets.id == asset_id).first()
    if not asset or not Path(asset.file_path).exists():
        raise HTTPException(status_code=404, detail="Original image not found")
    return FileResponse(asset.file_path)


@router.get("/files/generated/{poster_id}")
def serve_generated_image(poster_id: int, db: Session = Depends(get_db)):
    poster = db.query(GeneratedPosters).filter(GeneratedPosters.id == poster_id).first()
    if not poster or not Path(poster.file_path).exists():
        raise HTTPException(status_code=404, detail="Generated image not found")
    return FileResponse(poster.file_path)
