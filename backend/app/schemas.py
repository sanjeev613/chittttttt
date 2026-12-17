"""Pydantic request and response schemas."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str
    password: str


class RegionBox(BaseModel):
    x: int
    y: int
    w: int
    h: int
    font_size: Optional[int] = None
    font_color: str = "#FFFFFF"
    bg_color: str = "auto"
    align: str = "center"
    original_text: Optional[str] = None
    name: Optional[str] = None


class TemplateRegionsUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    background_mask_mode: Optional[str] = None
    month_region: Optional[RegionBox] = None
    slot_region: Optional[RegionBox] = None
    protected_regions: Optional[List[RegionBox]] = None


class ThemeUpdate(BaseModel):
    name: Optional[str] = None
    primary_color: Optional[str] = None
    secondary_color: Optional[str] = None
    accent_color: Optional[str] = None
    text_color: Optional[str] = None
    pattern_style: Optional[str] = None
    is_active: Optional[bool] = None


class CampaignSettingsUpdate(BaseModel):
    enable_current_month: Optional[bool] = None
    enable_next_month: Optional[bool] = None
    timezone: Optional[str] = None
    require_manual_approval: Optional[bool] = None
    demo_mode: Optional[bool] = None


class SlotRuleItem(BaseModel):
    id: Optional[int] = None
    name: str
    min_day: int = Field(ge=1, le=31)
    max_day: int = Field(ge=1, le=31)
    booked_slots: int = Field(ge=0, le=500)
    display_format: str = "{slots} Slots Booked"
    is_active: bool = True


class SlotSettingsUpdate(BaseModel):
    rules: List[SlotRuleItem]


class AutomationSettingsUpdate(BaseModel):
    is_enabled: bool
    delivery_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    timezone: str = "Asia/Kolkata"


class WhatsAppConfigUpdate(BaseModel):
    phone_number_id: Optional[str] = None
    business_account_id: Optional[str] = None
    access_token: Optional[str] = None
    owner_whatsapp_number: Optional[str] = None
    use_template_fallback: Optional[bool] = None
    template_name: Optional[str] = None


class WhatsAppTestRequest(BaseModel):
    recipient_number: Optional[str] = None


class AIConfigUpdate(BaseModel):
    provider: str = "gemini"  # 'gemini' | 'openai' | 'opencv_local'
    model_name: Optional[str] = None
    api_key: Optional[str] = None
