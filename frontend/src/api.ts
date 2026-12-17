import type {
  AllSettings,
  ColourTheme,
  DashboardData,
  GeneratedPoster,
  PosterTemplate,
  SlotRule,
  WhatsAppLog,
} from './types'

const TOKEN_KEY = 'chitposter_token'

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token: string | null) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token)
  } else {
    localStorage.removeItem(TOKEN_KEY)
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken()
  const headers = new Headers(options.headers || {})
  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }
  if (!(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  const res = await fetch(path, { ...options, headers })
  if (res.status === 401) {
    setToken(null)
    window.dispatchEvent(new Event('chitposter:unauthorized'))
  }
  if (!res.ok) {
    let msg = `Request failed (${res.status})`
    try {
      const err = await res.json()
      msg = err.detail || err.error || msg
    } catch {
      // ignore
    }
    throw new Error(msg)
  }
  return res.json() as Promise<T>
}

export const api = {
  login: (username: string, password: string) =>
    request<{ access_token: string; user: { id: number; username: string; full_name: string } }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  me: () => request<{ id: number; username: string; full_name: string }>('/api/auth/me'),
  dashboard: () => request<DashboardData>('/api/dashboard'),
  listTemplates: () => request<PosterTemplate[]>('/api/templates'),
  uploadTemplate: (file: File, name: string, description: string) => {
    const fd = new FormData()
    fd.append('file', file)
    fd.append('name', name)
    fd.append('description', description)
    return request<PosterTemplate>('/api/templates/upload', { method: 'POST', body: fd })
  },
  updateTemplateRegions: (
    id: number,
    payload: {
      name?: string
      background_mask_mode?: string
      month_region?: unknown
      slot_region?: unknown
      protected_regions?: unknown[]
    }
  ) => request<PosterTemplate>(`/api/templates/${id}/regions`, { method: 'PUT', body: JSON.stringify(payload) }),
  activateTemplate: (id: number) => request<PosterTemplate>(`/api/templates/${id}/activate`, { method: 'POST' }),
  deactivateTemplate: (id: number) => request<PosterTemplate>(`/api/templates/${id}/deactivate`, { method: 'POST' }),
  deleteTemplate: (id: number) => request<{ status: string; id: number }>(`/api/templates/${id}`, { method: 'DELETE' }),

  todaysPosters: () => request<{ run_date: string; posters: GeneratedPoster[] }>('/api/posters/today'),
  generatePosters: (force = true, sendWhatsapp = false) =>
    request<{ status: string; generated_count: number }>(`/api/posters/generate?force=${force}&send_whatsapp=${sendWhatsapp}`, {
      method: 'POST',
    }),
  regeneratePoster: (id: number) => request<GeneratedPoster>(`/api/posters/${id}/regenerate`, { method: 'POST' }),
  approvePoster: (id: number) => request<GeneratedPoster>(`/api/posters/${id}/approve`, { method: 'POST' }),
  rejectPoster: (id: number) => request<GeneratedPoster>(`/api/posters/${id}/reject`, { method: 'POST' }),
  sendPosterWhatsApp: (id: number) =>
    request<{ status: string; message_id?: string; error?: string }>(`/api/posters/${id}/send-whatsapp`, {
      method: 'POST',
    }),
  sendAllWhatsApp: () =>
    request<{ sent_count: number; results: { poster_id: number; status: string; error?: string }[] }>(
      '/api/posters/send-all-whatsapp',
      { method: 'POST' }
    ),

  listThemes: () => request<ColourTheme[]>('/api/themes'),
  updateTheme: (id: number, payload: Partial<ColourTheme>) =>
    request<ColourTheme>(`/api/themes/${id}`, { method: 'PUT', body: JSON.stringify(payload) }),

  getSettings: () => request<AllSettings>('/api/settings'),
  updateCampaign: (payload: Partial<AllSettings['campaign']>) =>
    request('/api/settings/campaign', { method: 'PUT', body: JSON.stringify(payload) }),
  updateSlots: (rules: SlotRule[]) =>
    request('/api/settings/slots', { method: 'PUT', body: JSON.stringify({ rules }) }),
  updateAutomation: (payload: { is_enabled: boolean; delivery_time: string; timezone: string }) =>
    request('/api/settings/automation', { method: 'PUT', body: JSON.stringify(payload) }),
  updateAISettings: (payload: { provider: string; model_name?: string; api_key?: string }) =>
    request<{ status: string; provider: string; is_configured: boolean }>('/api/settings/ai', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  updateWhatsAppConfig: (payload: {
    phone_number_id?: string
    business_account_id?: string
    access_token?: string
    owner_whatsapp_number?: string
    use_template_fallback?: boolean
    template_name?: string
  }) => request('/api/whatsapp/config', { method: 'PUT', body: JSON.stringify(payload) }),
  testWhatsApp: (recipientNumber?: string) =>
    request<{ success: boolean; mode?: string; message_id?: string; error?: string; note?: string }>(
      '/api/whatsapp/test',
      { method: 'POST', body: JSON.stringify({ recipient_number: recipientNumber || null }) }
    ),
  whatsappLogs: () => request<WhatsAppLog[]>('/api/whatsapp/logs'),
  history: () => request<GeneratedPoster[]>('/api/history'),

  downloadFile: async (url: string, filename: string) => {
    const token = getToken()
    const res = await fetch(url, { headers: token ? { Authorization: `Bearer ${token}` } : {} })
    if (!res.ok) throw new Error('Download failed')
    const blob = await res.blob()
    const objUrl = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = objUrl
    a.download = filename
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(objUrl)
  },
}
