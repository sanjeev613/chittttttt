"""SQLAlchemy ORM models for ChitPoster AI."""

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AdminUsers(Base):
    __tablename__ = "admin_users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    email = Column(String(120), unique=True, nullable=True)
    full_name = Column(String(120), default="Business Owner")
    password_hash = Column(String(256), nullable=False)
    role = Column(String(32), default="admin")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    last_login_at = Column(DateTime(timezone=True), nullable=True)


class OriginalPosterAssets(Base):
    __tablename__ = "original_poster_assets"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    file_path = Column(String(512), nullable=False)
    backup_path = Column(String(512), nullable=False)
    width = Column(Integer, nullable=False)
    height = Column(Integer, nullable=False)
    file_size = Column(Integer, nullable=False)
    sha256_hash = Column(String(64), nullable=False)
    mime_type = Column(String(64), default="image/png")
    ocr_snapshot = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    templates = relationship("PosterTemplates", back_populates="original_asset")


class PosterTemplates(Base):
    __tablename__ = "poster_templates"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    description = Column(Text, default="")
    is_active = Column(Boolean, default=True, index=True)
    original_asset_id = Column(Integer, ForeignKey("original_poster_assets.id"), nullable=False)
    # Smart Poster Template Editor regions: {x, y, w, h, font_size, font_color, bg_color, align, original_text}
    month_region = Column(JSON, nullable=True)
    slot_region = Column(JSON, nullable=True)
    # Explicit locked regions marked by the owner (logo, photos, phone numbers, tables)
    protected_regions = Column(JSON, default=list)
    # Background detection strategy: 'auto_edge', 'border_color', 'outer_frame'
    background_mask_mode = Column(String(32), default="border_color")
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    original_asset = relationship("OriginalPosterAssets", back_populates="templates")
    generated_posters = relationship("GeneratedPosters", back_populates="template")


class ColourThemes(Base):
    __tablename__ = "colour_themes"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(80), nullable=False, unique=True)
    display_order = Column(Integer, nullable=False, default=1)
    primary_color = Column(String(16), nullable=False)
    secondary_color = Column(String(16), nullable=False)
    accent_color = Column(String(16), nullable=False)
    text_color = Column(String(16), nullable=False, default="#FFFFFF")
    pattern_style = Column(String(40), nullable=False, default="geometric_grid")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    generated_posters = relationship("GeneratedPosters", back_populates="theme")


class GeneratedPosters(Base):
    __tablename__ = "generated_posters"

    id = Column(Integer, primary_key=True, index=True)
    template_id = Column(Integer, ForeignKey("poster_templates.id"), nullable=False)
    theme_id = Column(Integer, ForeignKey("colour_themes.id"), nullable=False)
    run_date = Column(String(16), nullable=False, index=True)  # YYYY-MM-DD in IST
    campaign_type = Column(String(32), nullable=False, default="current_month")
    campaign_month = Column(String(40), nullable=False)
    booked_slots = Column(Integer, nullable=False)
    variation_number = Column(Integer, nullable=False)
    file_path = Column(String(512), nullable=False)
    width = Column(Integer, nullable=False)
    height = Column(Integer, nullable=False)
    validation_status = Column(String(32), default="passed", index=True)
    validation_report = Column(JSON, default=dict)
    approval_status = Column(String(32), default="pending", index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    template = relationship("PosterTemplates", back_populates="generated_posters")
    theme = relationship("ColourThemes", back_populates="generated_posters")
    delivery_logs = relationship("WhatsAppDeliveryLogs", back_populates="generated_poster")


class CampaignSettings(Base):
    __tablename__ = "campaign_settings"

    id = Column(Integer, primary_key=True, index=True)
    enable_current_month = Column(Boolean, default=True)
    enable_next_month = Column(Boolean, default=False)
    timezone = Column(String(64), default="Asia/Kolkata")
    require_manual_approval = Column(Boolean, default=False)
    demo_mode = Column(Boolean, default=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class SlotConfigurations(Base):
    __tablename__ = "slot_configurations"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(64), nullable=False)
    min_day = Column(Integer, nullable=False)
    max_day = Column(Integer, nullable=False)
    booked_slots = Column(Integer, nullable=False)
    display_format = Column(String(80), default="{slots} Slots Booked")
    is_active = Column(Boolean, default=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class AutomationSchedules(Base):
    __tablename__ = "automation_schedules"

    id = Column(Integer, primary_key=True, index=True)
    is_enabled = Column(Boolean, default=False)
    delivery_time = Column(String(8), default="08:00")  # HH:MM 24h
    timezone = Column(String(64), default="Asia/Kolkata")
    last_run_at = Column(DateTime(timezone=True), nullable=True)
    last_run_status = Column(String(32), default="never")
    last_run_date_ist = Column(String(16), nullable=True)
    last_error = Column(Text, nullable=True)
    next_run_at = Column(DateTime(timezone=True), nullable=True)
    retry_count = Column(Integer, default=0)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class WhatsAppConfigurations(Base):
    __tablename__ = "whatsapp_configurations"

    id = Column(Integer, primary_key=True, index=True)
    phone_number_id = Column(String(64), default="")
    business_account_id = Column(String(64), default="")
    access_token_encrypted = Column(Text, default="")
    owner_whatsapp_number = Column(String(32), default="")
    use_template_fallback = Column(Boolean, default=True)
    template_name = Column(String(120), default="chit_daily_poster")
    is_configured = Column(Boolean, default=False)
    last_verified_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class WhatsAppDeliveryLogs(Base):
    __tablename__ = "whatsapp_delivery_logs"
    __table_args__ = (
        UniqueConstraint(
            "generated_poster_id",
            "run_date",
            "recipient_number",
            "is_test",
            name="uq_poster_delivery_per_day",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    generated_poster_id = Column(Integer, ForeignKey("generated_posters.id"), nullable=True)
    run_date = Column(String(16), nullable=False, index=True)
    recipient_number = Column(String(32), nullable=False)
    message_id = Column(String(128), nullable=True, index=True)
    status = Column(String(32), default="queued", index=True)
    caption = Column(Text, default="")
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0)
    is_test = Column(Boolean, default=False)
    sent_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    generated_poster = relationship("GeneratedPosters", back_populates="delivery_logs")


class AuditLogs(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    actor = Column(String(64), default="system")
    action = Column(String(80), nullable=False, index=True)
    details = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class AIConfigurations(Base):
    __tablename__ = "ai_configurations"

    id = Column(Integer, primary_key=True, index=True)
    provider = Column(String(32), default="opencv_local")  # 'gemini' | 'openai' | 'opencv_local'
    model_name = Column(String(80), default="gemini-2.0-flash-exp-image-generation")
    api_key_encrypted = Column(Text, default="")
    is_configured = Column(Boolean, default=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
