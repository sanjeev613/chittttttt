"""Automated daily poster generation, validation, and WhatsApp delivery scheduler."""

import threading
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy.orm import Session

from app.config import DEFAULT_TIMEZONE, GENERATED_DIR
from app.database import SessionLocal
from app.models import (
    AIConfigurations,
    AuditLogs,
    AutomationSchedules,
    CampaignSettings,
    ColourThemes,
    GeneratedPosters,
    PosterTemplates,
)
from app.security import decrypt_secret
from app.services.ai_image_engine import generate_variation_with_ai
from app.services.date_slots import get_campaign_date_context
from app.services.image_engine import generate_poster_variation
from app.services.whatsapp_service import send_poster_to_owner

_scheduler: Optional[BackgroundScheduler] = None
_run_lock = threading.Lock()


def run_daily_workflow(
    db: Session,
    triggered_by: str = "scheduler",
    force_regenerate: bool = False,
    override_date: Optional[date] = None,
    send_whatsapp: bool = True,
) -> Dict[str, Any]:
    """
    Execute the 9-step automated daily workflow:
    1. Read current Indian date & time
    2. Retrieve active original poster template
    3. Identify current & next campaign months
    4. Calculate booked slots
    5. Generate 5 different colour/pattern variations
    6. Validate all 5 images against original
    7. Save 5 generated images in DB/storage
    8. Send validated images to owner's WhatsApp (unless manual approval required)
    9. Record delivery status & generation history
    """
    with _run_lock:
        campaign = db.query(CampaignSettings).first()
        schedule = db.query(AutomationSchedules).first()
        tz_name = (campaign.timezone if campaign else None) or DEFAULT_TIMEZONE
        ctx = get_campaign_date_context(db=db, tz_name=tz_name, override_date=override_date)

        # Prevent duplicate scheduled runs for the same IST date
        if (
            triggered_by == "scheduler"
            and not force_regenerate
            and schedule
            and schedule.last_run_date_ist == ctx.run_date_str
            and schedule.last_run_status == "success"
        ):
            return {"status": "skipped", "reason": f"Already completed for {ctx.run_date_str}"}

        active_templates = (
            db.query(PosterTemplates)
            .filter(PosterTemplates.is_active.is_(True))
            .order_by(PosterTemplates.id.asc())
            .all()
        )
        active_templates = [t for t in active_templates if t.original_asset]
        if not active_templates:
            msg = "No active original poster template found. Please upload an original poster first."
            if schedule:
                schedule.last_run_at = datetime.now(timezone.utc)
                schedule.last_run_status = "failed"
                schedule.last_error = msg
                db.commit()
            return {"status": "failed", "error": msg, "generated_count": 0}

        themes = (
            db.query(ColourThemes)
            .filter(ColourThemes.is_active.is_(True))
            .order_by(ColourThemes.display_order.asc())
            .limit(5)
            .all()
        )
        if len(themes) < 5:
            msg = f"Expected 5 active colour themes, found {len(themes)}."
            return {"status": "failed", "error": msg, "generated_count": 0}

        two_month_slots = bool(campaign and campaign.enable_current_month and campaign.enable_next_month)
        ai_cfg = db.query(AIConfigurations).first()
        ai_key = decrypt_secret(ai_cfg.api_key_encrypted) if (ai_cfg and ai_cfg.api_key_encrypted) else ""
        use_ai = bool(ai_cfg and ai_cfg.provider in ("gemini", "openai") and ai_key)

        campaigns_to_run: List[tuple[str, str]] = []
        if use_ai:
            # AI edits the poster once per theme, updating 1 month or 2 months directly on the poster
            label = f"{ctx.current_month_label} & {ctx.next_month_label}" if two_month_slots else ctx.current_month_label
            campaigns_to_run.append(("current_month", label))
        else:
            if not campaign or campaign.enable_current_month:
                campaigns_to_run.append(("current_month", ctx.current_month_label))
            if campaign and campaign.enable_next_month:
                campaigns_to_run.append(("next_month", ctx.next_month_label))
            if not campaigns_to_run:
                campaigns_to_run.append(("current_month", ctx.current_month_label))

        created_posters: List[GeneratedPosters] = []
        all_passed = True
        batch_ts = int(datetime.now(timezone.utc).timestamp())

        for template in active_templates:
            original_path = Path(template.original_asset.file_path)
            for camp_type, camp_month in campaigns_to_run:
                existing_today = (
                    db.query(GeneratedPosters)
                    .filter(
                        GeneratedPosters.template_id == template.id,
                        GeneratedPosters.run_date == ctx.run_date_str,
                        GeneratedPosters.campaign_type == camp_type,
                    )
                    .order_by(GeneratedPosters.created_at.desc(), GeneratedPosters.variation_number.asc())
                    .all()
                )
                if existing_today and not force_regenerate:
                    created_posters.extend(existing_today[:5])
                    continue

                for idx, theme in enumerate(themes, start=1):
                    out_filename = f"{ctx.run_date_str}_tpl{template.id}_{camp_type}_v{idx}_theme{theme.id}_{batch_ts}.png"
                    out_path = GENERATED_DIR / ctx.run_date_str / out_filename

                    theme_dict = {
                        "primary_color": theme.primary_color,
                        "secondary_color": theme.secondary_color,
                        "accent_color": theme.accent_color,
                        "text_color": theme.text_color,
                        "pattern_style": theme.pattern_style,
                    }
                    if use_ai and ai_cfg:
                        result = generate_variation_with_ai(
                            provider=ai_cfg.provider,
                            api_key=ai_key,
                            model_name=ai_cfg.model_name,
                            original_path=original_path,
                            output_path=out_path,
                            theme={**theme_dict, "name": theme.name},
                            current_month_label=ctx.current_month_label,
                            next_month_label=ctx.next_month_label,
                            two_month_slots=two_month_slots,
                            booked_slots=ctx.booked_slots,
                            slot_display_text=ctx.slot_display_text,
                            original_ocr=template.original_asset.ocr_snapshot,
                        )
                    else:
                        result = generate_poster_variation(
                            original_path=original_path,
                            output_path=out_path,
                            theme=theme_dict,
                            month_region=template.month_region,
                            slot_region=template.slot_region,
                            protected_regions=template.protected_regions or [],
                            background_mask_mode=template.background_mask_mode or "border_color",
                            campaign_month_text=camp_month,
                            booked_slots=ctx.booked_slots,
                            slot_display_text=ctx.slot_display_text,
                            original_ocr=template.original_asset.ocr_snapshot,
                        )

                    val_status = result["validation_status"]
                    if val_status != "passed":
                        all_passed = False

                    poster_row = GeneratedPosters(
                        template_id=template.id,
                        theme_id=theme.id,
                        run_date=ctx.run_date_str,
                        campaign_type=camp_type,
                        campaign_month=camp_month,
                        booked_slots=ctx.booked_slots,
                        variation_number=idx,
                        file_path=str(out_path) if out_path.exists() else str(original_path),
                        width=result.get("width", template.original_asset.width),
                        height=result.get("height", template.original_asset.height),
                        validation_status=val_status,
                        validation_report=result["validation_report"],
                        approval_status="approved" if (val_status == "passed" and not (campaign and campaign.require_manual_approval)) else "pending",
                    )
                    db.add(poster_row)
                    db.flush()
                    created_posters.append(poster_row)

        db.commit()

        # Step 8: Send via WhatsApp if allowed
        delivery_results = []
        manual_approval_required = bool(campaign and campaign.require_manual_approval)
        if send_whatsapp and not manual_approval_required:
            for poster in created_posters:
                if poster.validation_status == "passed":
                    log = send_poster_to_owner(db, poster)
                    delivery_results.append({"poster_id": poster.id, "status": log.status, "message_id": log.message_id})

        if schedule:
            schedule.last_run_at = datetime.now(timezone.utc)
            schedule.last_run_date_ist = ctx.run_date_str
            schedule.last_run_status = "success" if all_passed else "needs_review"
            schedule.last_error = None if all_passed else "One or more variations failed validation."
            db.commit()

        db.add(
            AuditLogs(
                actor=triggered_by,
                action="daily_workflow_run",
                details={
                    "run_date": ctx.run_date_str,
                    "generated_count": len(created_posters),
                    "all_passed": all_passed,
                    "deliveries": len(delivery_results),
                },
            )
        )
        db.commit()

        return {
            "status": "success" if all_passed else "needs_review",
            "run_date": ctx.run_date_str,
            "generated_count": len(created_posters),
            "deliveries": delivery_results,
            "manual_approval_required": manual_approval_required,
        }


def _scheduled_job_wrapper() -> None:
    db = SessionLocal()
    try:
        schedule = db.query(AutomationSchedules).first()
        if schedule and schedule.is_enabled:
            run_daily_workflow(db, triggered_by="scheduler", force_regenerate=False, send_whatsapp=True)
    finally:
        db.close()


def sync_scheduler_job(schedule: Optional[AutomationSchedules] = None) -> None:
    """Register or update the APScheduler daily cron job from database settings."""
    global _scheduler
    if _scheduler is None:
        return

    if schedule is None:
        db = SessionLocal()
        try:
            schedule = db.query(AutomationSchedules).first()
        finally:
            db.close()

    job_id = "chitposter_daily_job"
    if _scheduler.get_job(job_id):
        _scheduler.remove_job(job_id)

    if not schedule or not schedule.is_enabled:
        return

    try:
        hour_str, min_str = (schedule.delivery_time or "08:00").split(":")
        hour, minute = int(hour_str), int(min_str)
    except Exception:
        hour, minute = 8, 0

    tz = ZoneInfo(schedule.timezone or DEFAULT_TIMEZONE)
    trigger = CronTrigger(hour=hour, minute=minute, timezone=tz)
    job = _scheduler.add_job(_scheduled_job_wrapper, trigger=trigger, id=job_id, replace_existing=True)

    db = SessionLocal()
    try:
        row = db.query(AutomationSchedules).first()
        if row and job.next_run_time:
            row.next_run_at = job.next_run_time
            db.commit()
    finally:
        db.close()


def start_scheduler() -> None:
    global _scheduler
    if _scheduler is None:
        _scheduler = BackgroundScheduler()
        _scheduler.start()
    sync_scheduler_job()


def shutdown_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
