"""Dynamic Indian timezone date, campaign month, and booked slot calculation."""

import calendar
from dataclasses import dataclass
from datetime import date, datetime
from typing import List, Optional, Tuple
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.config import DEFAULT_TIMEZONE
from app.models import SlotConfigurations

MONTH_NAMES = [
    "",
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]


@dataclass
class CampaignDateContext:
    now_ist: datetime
    today: date
    run_date_str: str
    current_month_label: str
    next_month_label: str
    booked_slots: int
    slot_display_text: str
    days_in_month: int
    is_leap_year: bool


def get_ist_now(tz_name: str = DEFAULT_TIMEZONE) -> datetime:
    """Return current timezone-aware datetime in the configured timezone (default Asia/Kolkata)."""
    return datetime.now(ZoneInfo(tz_name))


def compute_campaign_months(target_date: date) -> Tuple[str, str]:
    """Return (current_month_label, next_month_label) e.g. ('December 2026', 'January 2027')."""
    year = target_date.year
    month = target_date.month
    current_label = f"{MONTH_NAMES[month]} {year}"
    if month == 12:
        next_label = f"{MONTH_NAMES[1]} {year + 1}"
    else:
        next_label = f"{MONTH_NAMES[month + 1]} {year}"
    return current_label, next_label


def calculate_booked_slots_for_day(
    day: int,
    slot_rules: Optional[List[SlotConfigurations]] = None,
) -> Tuple[int, str]:
    """
    Calculate booked slots using configured rules or default business rules:
    1-10 -> 3, 11-20 -> 6, 21-31 -> 9.
    """
    if slot_rules:
        for rule in sorted(slot_rules, key=lambda r: r.min_day):
            if rule.is_active and rule.min_day <= day <= rule.max_day:
                fmt = rule.display_format or "{slots} Slots Booked"
                return rule.booked_slots, fmt.format(slots=rule.booked_slots)

    if 1 <= day <= 10:
        slots = 3
    elif 11 <= day <= 20:
        slots = 6
    else:
        slots = 9
    return slots, f"{slots} Slots Booked"


def get_campaign_date_context(
    db: Optional[Session] = None,
    tz_name: str = DEFAULT_TIMEZONE,
    override_date: Optional[date] = None,
) -> CampaignDateContext:
    """Compute complete date, month, leap-year, and booked slot context."""
    now_ist = get_ist_now(tz_name)
    today = override_date or now_ist.date()
    current_month_label, next_month_label = compute_campaign_months(today)

    slot_rules = None
    if db is not None:
        slot_rules = (
            db.query(SlotConfigurations)
            .filter(SlotConfigurations.is_active.is_(True))
            .order_by(SlotConfigurations.min_day.asc())
            .all()
        )

    booked_slots, slot_display_text = calculate_booked_slots_for_day(today.day, slot_rules)
    _, days_in_month = calendar.monthrange(today.year, today.month)
    is_leap = calendar.isleap(today.year)

    return CampaignDateContext(
        now_ist=now_ist,
        today=today,
        run_date_str=today.isoformat(),
        current_month_label=current_month_label,
        next_month_label=next_month_label,
        booked_slots=booked_slots,
        slot_display_text=slot_display_text,
        days_in_month=days_in_month,
        is_leap_year=is_leap,
    )
