"""Database seed data for initial startup."""

from sqlalchemy.orm import Session

from app.config import DEFAULT_ADMIN_PASSWORD, DEFAULT_ADMIN_USERNAME, DEFAULT_TIMEZONE
from app.models import (
    AIConfigurations,
    AdminUsers,
    AutomationSchedules,
    CampaignSettings,
    ColourThemes,
    SlotConfigurations,
    WhatsAppConfigurations,
)
from app.security import hash_password


DEFAULT_THEMES = [
    {
        "name": "Royal Blue + Gold",
        "display_order": 1,
        "primary_color": "#0F2B5B",
        "secondary_color": "#1E4B8F",
        "accent_color": "#D4AF37",
        "text_color": "#FFFFFF",
        "pattern_style": "art_deco_frame",
    },
    {
        "name": "Emerald Green + White",
        "display_order": 2,
        "primary_color": "#065F46",
        "secondary_color": "#10B981",
        "accent_color": "#FFFFFF",
        "text_color": "#FFFFFF",
        "pattern_style": "geometric_grid",
    },
    {
        "name": "Burgundy + Cream",
        "display_order": 3,
        "primary_color": "#6B1D2F",
        "secondary_color": "#9B2C46",
        "accent_color": "#FDF6E3",
        "text_color": "#FDF6E3",
        "pattern_style": "radial_mandala",
    },
    {
        "name": "Purple + Silver",
        "display_order": 4,
        "primary_color": "#3B1D60",
        "secondary_color": "#6D28D9",
        "accent_color": "#E2E8F0",
        "text_color": "#F8FAFC",
        "pattern_style": "diagonal_stripes",
    },
    {
        "name": "Orange + Dark Navy",
        "display_order": 5,
        "primary_color": "#0B192C",
        "secondary_color": "#1E3A5F",
        "accent_color": "#F97316",
        "text_color": "#FFFFFF",
        "pattern_style": "wave_ribbon",
    },
]

DEFAULT_SLOT_RULES = [
    {"name": "Early Month (1-10)", "min_day": 1, "max_day": 10, "booked_slots": 3, "display_format": "{slots} Slots Booked"},
    {"name": "Mid Month (11-20)", "min_day": 11, "max_day": 20, "booked_slots": 6, "display_format": "{slots} Slots Booked"},
    {"name": "Late Month (21-31)", "min_day": 21, "max_day": 31, "booked_slots": 9, "display_format": "{slots} Slots Booked"},
]


def seed_initial_data(db: Session) -> None:
    """Ensure required default records exist."""
    if not db.query(AdminUsers).filter(AdminUsers.username == DEFAULT_ADMIN_USERNAME).first():
        db.add(
            AdminUsers(
                username=DEFAULT_ADMIN_USERNAME,
                email="owner@chitposter.local",
                full_name="Chit Fund Owner",
                password_hash=hash_password(DEFAULT_ADMIN_PASSWORD),
                role="admin",
                is_active=True,
            )
        )

    if db.query(ColourThemes).count() == 0:
        for theme in DEFAULT_THEMES:
            db.add(ColourThemes(**theme, is_active=True))

    if db.query(CampaignSettings).count() == 0:
        db.add(
            CampaignSettings(
                enable_current_month=True,
                enable_next_month=False,
                timezone=DEFAULT_TIMEZONE,
                require_manual_approval=False,
                demo_mode=True,
            )
        )

    if db.query(SlotConfigurations).count() == 0:
        for rule in DEFAULT_SLOT_RULES:
            db.add(SlotConfigurations(**rule, is_active=True))

    if db.query(AutomationSchedules).count() == 0:
        db.add(
            AutomationSchedules(
                is_enabled=False,
                delivery_time="08:00",
                timezone=DEFAULT_TIMEZONE,
                last_run_status="never",
            )
        )

    if db.query(WhatsAppConfigurations).count() == 0:
        db.add(
            WhatsAppConfigurations(
                phone_number_id="",
                business_account_id="",
                access_token_encrypted="",
                owner_whatsapp_number="",
                use_template_fallback=True,
                template_name="chit_daily_poster",
                is_configured=False,
            )
        )

    if db.query(AIConfigurations).count() == 0:
        db.add(
            AIConfigurations(
                provider="opencv_local",
                model_name="gemini-2.0-flash-exp-image-generation",
                api_key_encrypted="",
                is_configured=False,
            )
        )

    db.commit()
