export interface RegionBox {
  x: number
  y: number
  w: number
  h: number
  font_size?: number | null
  font_color?: string
  bg_color?: string
  align?: string
  original_text?: string | null
  name?: string | null
}

export interface OriginalAsset {
  id: number
  filename: string
  width: number
  height: number
  file_size: number
  sha256_hash: string
  ocr_snapshot: Record<string, unknown>
  image_url: string
}

export interface PosterTemplate {
  id: number
  name: string
  description: string
  is_active: boolean
  background_mask_mode: string
  month_region: RegionBox | null
  slot_region: RegionBox | null
  protected_regions: RegionBox[]
  created_at: string | null
  updated_at: string | null
  asset: OriginalAsset | null
}

export interface ColourTheme {
  id: number
  name: string
  display_order: number
  primary_color: string
  secondary_color: string
  accent_color: string
  text_color?: string
  pattern_style: string
  is_active?: boolean
}

export interface ValidationReport {
  passed: boolean
  preservation_score: number
  ocr_engine?: string
  checks: { name: string; passed: boolean; detail: string }[]
  errors: string[]
}

export interface GeneratedPoster {
  id: number
  template_id: number
  theme_id: number
  theme: ColourTheme | null
  run_date: string
  campaign_type: string
  campaign_month: string
  booked_slots: number
  variation_number: number
  width: number
  height: number
  validation_status: 'passed' | 'failed' | 'needs_manual_review'
  validation_report: ValidationReport
  approval_status: 'pending' | 'approved' | 'rejected'
  image_url: string
  delivery: {
    id: number
    status: string
    message_id: string | null
    error_message: string | null
    sent_at: string | null
  } | null
  created_at: string | null
}

export interface DashboardData {
  current_date_ist: string
  current_time_ist: string
  current_campaign_month: string
  next_campaign_month: string
  booked_slots: number
  slot_display_text: string
  days_in_month: number
  is_leap_year: boolean
  demo_mode: boolean
  active_template: PosterTemplate | null
  todays_posters: GeneratedPoster[]
  whatsapp_status: {
    is_configured: boolean
    owner_whatsapp_number: string
    last_verified_at: string | null
  }
  automation: {
    is_enabled: boolean
    delivery_time: string
    timezone: string
    last_run_at: string | null
    last_run_status: string
    next_run_at: string | null
  }
}

export interface SlotRule {
  id?: number
  name: string
  min_day: number
  max_day: number
  booked_slots: number
  display_format: string
  is_active: boolean
}

export interface AllSettings {
  ai: {
    provider: 'gemini' | 'openai' | 'opencv_local'
    model_name: string
    has_api_key: boolean
    is_configured: boolean
  }
  campaign: {
    enable_current_month: boolean
    enable_next_month: boolean
    timezone: string
    require_manual_approval: boolean
    demo_mode: boolean
  }
  slots: SlotRule[]
  automation: {
    is_enabled: boolean
    delivery_time: string
    timezone: string
    last_run_at: string | null
    last_run_status: string
    next_run_at: string | null
  }
  whatsapp: {
    phone_number_id: string
    business_account_id: string
    has_access_token: boolean
    owner_whatsapp_number: string
    use_template_fallback: boolean
    template_name: string
    is_configured: boolean
  }
}

export interface WhatsAppLog {
  id: number
  generated_poster_id: number | null
  run_date: string
  recipient_number: string
  message_id: string | null
  status: string
  caption: string
  error_message: string | null
  retry_count: number
  is_test: boolean
  sent_at: string | null
}
