"""Official Meta WhatsApp Business Cloud API integration service."""

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import httpx
from sqlalchemy.orm import Session

from app.config import WHATSAPP_GRAPH_API_VERSION
from app.models import AuditLogs, CampaignSettings, GeneratedPosters, WhatsAppConfigurations, WhatsAppDeliveryLogs
from app.security import decrypt_secret


def _normalize_phone(phone: str) -> str:
    return "".join(ch for ch in (phone or "") if ch.isdigit())


def _graph_url(path: str) -> str:
    return f"https://graph.facebook.com/{WHATSAPP_GRAPH_API_VERSION}/{path.lstrip('/')}"


def send_test_whatsapp_message(
    db: Session,
    recipient_override: Optional[str] = None,
) -> Dict[str, Any]:
    """Send a test message to verify Meta WhatsApp Business Cloud API configuration."""
    wa = db.query(WhatsAppConfigurations).first()
    campaign = db.query(CampaignSettings).first()
    demo_mode = campaign.demo_mode if campaign else True

    if not wa:
        return {"success": False, "error": "WhatsApp configuration not initialized."}

    recipient = _normalize_phone(recipient_override or wa.owner_whatsapp_number)
    if not recipient:
        return {"success": False, "error": "Owner WhatsApp number is not configured."}

    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    test_text = (
        f"ChitPoster AI Test Message ({now_str})\n"
        "Your WhatsApp Business Cloud API integration is active and ready to deliver daily chit posters."
    )

    if demo_mode:
        msg_id = f"wamid.DEMO_TEST_{uuid.uuid4().hex[:12]}"
        log = WhatsAppDeliveryLogs(
            generated_poster_id=None,
            run_date=datetime.now(timezone.utc).date().isoformat(),
            recipient_number=recipient,
            message_id=msg_id,
            status="sent",
            caption=test_text,
            is_test=True,
        )
        db.add(log)
        db.add(AuditLogs(actor="admin", action="whatsapp_test_demo", details={"recipient": recipient, "message_id": msg_id}))
        db.commit()
        return {
            "success": True,
            "mode": "demo",
            "message_id": msg_id,
            "status": "sent",
            "note": "Demo mode is enabled. Switch off Demo Mode in Automation Settings to send via live Meta Cloud API.",
        }

    token = decrypt_secret(wa.access_token_encrypted)
    if not wa.phone_number_id or not token:
        return {"success": False, "error": "Phone Number ID and Access Token are required for live WhatsApp delivery."}

    headers = {"Authorization": f"Bearer {token}"}
    payload = {
        "messaging_product": "whatsapp",
        "to": recipient,
        "type": "text",
        "text": {"preview_url": False, "body": test_text},
    }

    try:
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(_graph_url(f"{wa.phone_number_id}/messages"), headers=headers, json=payload)
            data = resp.json()
        if resp.status_code >= 400:
            err_msg = data.get("error", {}).get("message", resp.text)
            log = WhatsAppDeliveryLogs(
                generated_poster_id=None,
                run_date=datetime.now(timezone.utc).date().isoformat(),
                recipient_number=recipient,
                status="failed",
                caption=test_text,
                error_message=err_msg,
                is_test=True,
            )
            db.add(log)
            db.commit()
            return {"success": False, "mode": "live", "error": err_msg}

        msg_id = (data.get("messages") or [{}])[0].get("id", "")
        wa.last_verified_at = datetime.now(timezone.utc)
        log = WhatsAppDeliveryLogs(
            generated_poster_id=None,
            run_date=datetime.now(timezone.utc).date().isoformat(),
            recipient_number=recipient,
            message_id=msg_id,
            status="sent",
            caption=test_text,
            is_test=True,
        )
        db.add(log)
        db.add(AuditLogs(actor="admin", action="whatsapp_test_live", details={"recipient": recipient, "message_id": msg_id}))
        db.commit()
        return {"success": True, "mode": "live", "message_id": msg_id, "status": "sent"}
    except Exception as exc:
        return {"success": False, "mode": "live", "error": str(exc)}


def send_poster_to_owner(
    db: Session,
    poster: GeneratedPosters,
    force_retry: bool = False,
) -> WhatsAppDeliveryLogs:
    """
    Send a validated generated poster image to the owner's WhatsApp chat.
    Prevents duplicate sends on the same run_date unless explicitly retrying a failed log.
    """
    wa = db.query(WhatsAppConfigurations).first()
    campaign = db.query(CampaignSettings).first()
    demo_mode = campaign.demo_mode if campaign else True
    recipient = _normalize_phone(wa.owner_whatsapp_number if wa else "")

    existing = (
        db.query(WhatsAppDeliveryLogs)
        .filter(
            WhatsAppDeliveryLogs.generated_poster_id == poster.id,
            WhatsAppDeliveryLogs.run_date == poster.run_date,
            WhatsAppDeliveryLogs.recipient_number == (recipient or "unconfigured"),
            WhatsAppDeliveryLogs.is_test.is_(False),
        )
        .first()
    )
    if existing and existing.status in ("sent", "delivered", "read"):
        return existing
    if existing and not force_retry and existing.status == "failed" and existing.retry_count >= 3:
        return existing

    caption = (
        f"ChitPoster AI | Date: {poster.run_date}\n"
        f"Campaign: {poster.campaign_month} | Booked Slots: {poster.booked_slots}\n"
        f"Variation #{poster.variation_number} ({poster.theme.name if poster.theme else 'Theme'})"
    )

    if existing:
        log = existing
        log.retry_count += 1
        log.caption = caption
    else:
        log = WhatsAppDeliveryLogs(
            generated_poster_id=poster.id,
            run_date=poster.run_date,
            recipient_number=recipient or "unconfigured",
            status="queued",
            caption=caption,
            is_test=False,
        )
        db.add(log)
        db.flush()

    if poster.validation_status != "passed":
        log.status = "failed"
        log.error_message = "Blocked by Image Validation Engine: poster did not pass content preservation checks."
        db.commit()
        return log

    if not recipient:
        log.status = "failed"
        log.error_message = "Owner WhatsApp number is not configured."
        db.commit()
        return log

    if demo_mode:
        log.message_id = f"wamid.DEMO_{poster.id}_{uuid.uuid4().hex[:8]}"
        log.status = "delivered"
        log.error_message = None
        log.sent_at = datetime.now(timezone.utc)
        db.commit()
        return log

    token = decrypt_secret(wa.access_token_encrypted) if wa else ""
    if not wa or not wa.phone_number_id or not token:
        log.status = "failed"
        log.error_message = "Live WhatsApp Phone Number ID or Access Token missing."
        db.commit()
        return log

    image_path = Path(poster.file_path)
    if not image_path.exists():
        log.status = "failed"
        log.error_message = f"Generated poster file missing at {image_path}"
        db.commit()
        return log

    headers = {"Authorization": f"Bearer {token}"}
    try:
        with httpx.Client(timeout=30.0) as client:
            # Step 1: Upload image media to Meta Cloud API
            with open(image_path, "rb") as img_file:
                files = {"file": (image_path.name, img_file, "image/png")}
                data = {"messaging_product": "whatsapp", "type": "image/png"}
                media_resp = client.post(_graph_url(f"{wa.phone_number_id}/media"), headers=headers, files=files, data=data)
            media_json = media_resp.json()
            if media_resp.status_code >= 400 or "id" not in media_json:
                raise RuntimeError(media_json.get("error", {}).get("message", media_resp.text))
            media_id = media_json["id"]

            # Step 2: Send image message with caption
            msg_payload = {
                "messaging_product": "whatsapp",
                "to": recipient,
                "type": "image",
                "image": {"id": media_id, "caption": caption},
            }
            msg_resp = client.post(_graph_url(f"{wa.phone_number_id}/messages"), headers=headers, json=msg_payload)
            msg_json = msg_resp.json()

            # Step 3: If 24-hour customer service window expired & template fallback is enabled
            if msg_resp.status_code >= 400 and wa.use_template_fallback and wa.template_name:
                tpl_payload = {
                    "messaging_product": "whatsapp",
                    "to": recipient,
                    "type": "template",
                    "template": {
                        "name": wa.template_name,
                        "language": {"code": "en"},
                        "components": [
                            {
                                "type": "header",
                                "parameters": [{"type": "image", "image": {"id": media_id}}],
                            },
                            {
                                "type": "body",
                                "parameters": [
                                    {"type": "text", "text": poster.campaign_month},
                                    {"type": "text", "text": str(poster.booked_slots)},
                                    {"type": "text", "text": str(poster.variation_number)},
                                ],
                            },
                        ],
                    },
                }
                msg_resp = client.post(_graph_url(f"{wa.phone_number_id}/messages"), headers=headers, json=tpl_payload)
                msg_json = msg_resp.json()

            if msg_resp.status_code >= 400:
                raise RuntimeError(msg_json.get("error", {}).get("message", msg_resp.text))

            log.message_id = (msg_json.get("messages") or [{}])[0].get("id", "")
            log.status = "sent"
            log.error_message = None
            log.sent_at = datetime.now(timezone.utc)
    except Exception as exc:
        log.status = "failed"
        log.error_message = str(exc)

    db.commit()
    return log
