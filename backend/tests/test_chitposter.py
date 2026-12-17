"""Comprehensive test suite for ChitPoster AI."""

import os
import tempfile
from datetime import date
from pathlib import Path

# Isolate tests from the user's live chitposter.db
_TEST_DB_DIR = tempfile.mkdtemp(prefix="chitposter_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TEST_DB_DIR, 'test_chitposter.db').as_posix()}"

import pytest
from fastapi.testclient import TestClient

from app.config import DEFAULT_ADMIN_PASSWORD, DEFAULT_ADMIN_USERNAME
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import CampaignSettings, GeneratedPosters, WhatsAppConfigurations, WhatsAppDeliveryLogs
from app.seed import DEFAULT_THEMES, seed_initial_data
from app.security import decrypt_secret, encrypt_secret
from app.services.date_slots import calculate_booked_slots_for_day, compute_campaign_months, get_campaign_date_context
from app.services.image_engine import create_sample_chit_poster, generate_poster_variation
from app.services.whatsapp_service import send_poster_to_owner


def test_month_transitions_and_year_boundaries():
    assert compute_campaign_months(date(2026, 12, 17)) == ("December 2026", "January 2027")
    assert compute_campaign_months(date(2027, 1, 5)) == ("January 2027", "February 2027")
    assert compute_campaign_months(date(2027, 11, 30)) == ("November 2027", "December 2027")


def test_leap_year_and_february_context():
    ctx_non_leap = get_campaign_date_context(override_date=date(2026, 2, 28))
    assert ctx_non_leap.days_in_month == 28
    assert ctx_non_leap.is_leap_year is False
    assert ctx_non_leap.booked_slots == 9

    ctx_leap = get_campaign_date_context(override_date=date(2024, 2, 29))
    assert ctx_leap.days_in_month == 29
    assert ctx_leap.is_leap_year is True
    assert ctx_leap.booked_slots == 9


def test_all_three_booked_slot_periods():
    for d in (1, 5, 10):
        slots, txt = calculate_booked_slots_for_day(d)
        assert slots == 3
        assert txt == "3 Slots Booked"

    for d in (11, 15, 20):
        slots, txt = calculate_booked_slots_for_day(d)
        assert slots == 6
        assert txt == "6 Slots Booked"

    for d in (21, 25, 31):
        slots, txt = calculate_booked_slots_for_day(d)
        assert slots == 9
        assert txt == "9 Slots Booked"


def test_token_encryption_roundtrip():
    secret = "EAAGm0PX4ZCpsBA_test_secret_token"
    enc = encrypt_secret(secret)
    assert enc != secret
    assert decrypt_secret(enc) == secret


def test_image_preservation_and_five_variations(tmp_path: Path):
    orig = tmp_path / "original.png"
    month_reg, slot_reg, protected_regs = create_sample_chit_poster(orig)

    # Missing regions must stop automatic processing
    missing_res = generate_poster_variation(
        original_path=orig,
        output_path=tmp_path / "missing.png",
        theme=DEFAULT_THEMES[0],
        month_region=None,
        slot_region=None,
        protected_regions=protected_regs,
        background_mask_mode="outer_frame",
        campaign_month_text="December 2026",
        booked_slots=6,
        slot_display_text="6 Slots Booked",
    )
    assert missing_res["validation_status"] == "needs_manual_review"
    assert missing_res["validation_report"]["passed"] is False

    # Month-only template (slot_region=None) must also pass and generate all 5 colour variations
    month_only_res = generate_poster_variation(
        original_path=orig,
        output_path=tmp_path / "month_only.png",
        theme=DEFAULT_THEMES[1],
        month_region=month_reg,
        slot_region=None,
        protected_regions=protected_regs,
        background_mask_mode="border_color",
        campaign_month_text="December 2026",
        booked_slots=6,
        slot_display_text="6 Slots Booked",
    )
    assert month_only_res["validation_status"] == "passed"
    assert month_only_res["validation_report"]["preservation_score"] >= 99.5

    # All 5 variations must pass >= 99.5% protected content preservation
    for idx, theme in enumerate(DEFAULT_THEMES, start=1):
        out = tmp_path / f"var_{idx}.png"
        res = generate_poster_variation(
            original_path=orig,
            output_path=out,
            theme=theme,
            month_region=month_reg,
            slot_region=slot_reg,
            protected_regions=protected_regs,
            background_mask_mode="outer_frame",
            campaign_month_text="January 2027",
            booked_slots=9,
            slot_display_text="9 Slots Booked",
        )
        assert out.exists()
        assert res["validation_status"] == "passed"
        assert res["validation_report"]["preservation_score"] >= 99.5


def test_end_to_end_api_and_whatsapp_failure_handling():
    with TestClient(app) as client:
        # 1. Login
        login_resp = client.post(
            "/api/auth/login",
            json={"username": DEFAULT_ADMIN_USERNAME, "password": DEFAULT_ADMIN_PASSWORD},
        )
        assert login_resp.status_code == 200
        token = login_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 2. Create sample template & generate 5 variations
        tpl_resp = client.post("/api/templates/create-sample", headers=headers)
        assert tpl_resp.status_code == 200
        created_tpl_id = tpl_resp.json()["id"]

        gen_resp = client.post("/api/posters/generate?force=true&send_whatsapp=false", headers=headers)
        assert gen_resp.status_code == 200
        assert gen_resp.json()["generated_count"] == 5

        today_resp = client.get("/api/posters/today", headers=headers)
        assert today_resp.status_code == 200
        posters = today_resp.json()["posters"]
        assert len(posters) == 5
        assert all(p["validation_status"] == "passed" for p in posters)

        # 3. Download ZIP of all 5
        zip_resp = client.get("/api/posters/download-all", headers=headers)
        assert zip_resp.status_code == 200
        assert zip_resp.headers["content-type"] == "application/zip"

        # 4. WhatsApp failure handling when owner number is missing
        db = SessionLocal()
        orig_wa_number = ""
        try:
            wa = db.query(WhatsAppConfigurations).first()
            orig_wa_number = wa.owner_whatsapp_number
            wa.owner_whatsapp_number = ""
            db.commit()
            poster_row = db.query(GeneratedPosters).filter(GeneratedPosters.template_id == created_tpl_id).first()
            log = send_poster_to_owner(db, poster_row, force_retry=True)
            assert log.status == "failed"
            assert "not configured" in (log.error_message or "").lower()

            # 5. Live mode without token fails safely without crashing
            camp = db.query(CampaignSettings).first()
            camp.demo_mode = False
            wa.owner_whatsapp_number = "919876543210"
            wa.phone_number_id = ""
            db.commit()
            log2 = send_poster_to_owner(db, poster_row, force_retry=True)
            assert log2.status == "failed"
            assert "missing" in (log2.error_message or "").lower()

            # Restore demo_mode=True and owner number
            camp.demo_mode = True
            wa.owner_whatsapp_number = orig_wa_number
            db.commit()
        finally:
            db.close()

        del_resp = client.delete(f"/api/templates/{created_tpl_id}", headers=headers)
        assert del_resp.status_code == 200
