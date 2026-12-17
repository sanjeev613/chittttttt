import React, { useCallback, useEffect, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import {
  AlertTriangle,
  Calendar,
  CheckCircle2,
  Clock,
  Download,
  Eye,
  History,
  Image as ImageIcon,
  LayoutDashboard,
  Lock,
  LogOut,
  Menu,
  MessageSquare,
  Palette,
  RefreshCw,
  Send,
  Settings,
  ShieldCheck,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  Trash2,
  Upload,
  X,
  XCircle,
} from 'lucide-react'
import { api, getToken, setToken } from './api'
import { ComparisonSlider } from './components/ComparisonSlider'
import { SmartTemplateEditor } from './components/SmartTemplateEditor'
import type {
  AllSettings,
  ColourTheme,
  DashboardData,
  GeneratedPoster,
  PosterTemplate,
  WhatsAppLog,
} from './types'

type NavTab = 'dashboard' | 'originals' | 'studio' | 'settings' | 'history'

export default function App() {
  const [authed, setAuthed] = useState<boolean>(!!getToken())
  const [username, setUsername] = useState('admin')
  const [password, setPassword] = useState('')
  const [loginError, setLoginError] = useState('')
  const [tab, setTab] = useState<NavTab>('dashboard')
  const [mobileMenu, setMobileMenu] = useState(false)

  const [dashboard, setDashboard] = useState<DashboardData | null>(null)
  const [templates, setTemplates] = useState<PosterTemplate[]>([])
  const [themes, setThemes] = useState<ColourTheme[]>([])
  const [settings, setSettings] = useState<AllSettings | null>(null)
  const [history, setHistory] = useState<GeneratedPoster[]>([])
  const [waLogs, setWaLogs] = useState<WhatsAppLog[]>([])

  const [selectedTemplateId, setSelectedTemplateId] = useState<number | null>(null)
  const [selectedPoster, setSelectedPoster] = useState<GeneratedPoster | null>(null)
  const [busy, setBusy] = useState<string | null>(null)
  const [toast, setToast] = useState<{ type: 'ok' | 'err'; msg: string } | null>(null)

  // Upload form state (supports 1 or multiple original posters)
  const [uploadName, setUploadName] = useState('Monthly Chit Scheme')
  const [uploadFiles, setUploadFiles] = useState<File[]>([])

  // WhatsApp form state
  const [waForm, setWaForm] = useState({
    phone_number_id: '',
    business_account_id: '',
    access_token: '',
    owner_whatsapp_number: '',
    use_template_fallback: true,
    template_name: 'chit_daily_poster',
  })

  // AI Image Engine form state
  const [aiForm, setAiForm] = useState({
    provider: 'opencv_local' as 'gemini' | 'openai' | 'opencv_local',
    model_name: 'gemini-2.0-flash-exp-image-generation',
    api_key: '',
  })

  const notify = useCallback((type: 'ok' | 'err', msg: string) => {
    setToast({ type, msg })
    setTimeout(() => setToast(null), 4500)
  }, [])

  const loadAll = useCallback(async () => {
    try {
      const [d, tpls, thms, stgs, hist, logs] = await Promise.all([
        api.dashboard(),
        api.listTemplates(),
        api.listThemes(),
        api.getSettings(),
        api.history(),
        api.whatsappLogs(),
      ])
      setDashboard(d)
      setTemplates(tpls)
      setThemes(thms)
      setSettings(stgs)
      setHistory(hist)
      setWaLogs(logs)
      setWaForm((prev) => ({
        ...prev,
        phone_number_id: stgs.whatsapp.phone_number_id || '',
        business_account_id: stgs.whatsapp.business_account_id || '',
        owner_whatsapp_number: stgs.whatsapp.owner_whatsapp_number || '',
        use_template_fallback: stgs.whatsapp.use_template_fallback,
        template_name: stgs.whatsapp.template_name || 'chit_daily_poster',
      }))
      if (stgs.ai) {
        setAiForm((prev) => ({
          ...prev,
          provider: stgs.ai.provider || 'opencv_local',
          model_name: stgs.ai.model_name || 'gemini-2.0-flash-exp-image-generation',
        }))
      }
      if (d.active_template && !selectedTemplateId) {
        setSelectedTemplateId(d.active_template.id)
      } else if (tpls.length > 0 && !selectedTemplateId) {
        setSelectedTemplateId(tpls[0].id)
      }
      if (d.todays_posters.length > 0 && !selectedPoster) {
        setSelectedPoster(d.todays_posters[0])
      }
    } catch (err) {
      notify('err', err instanceof Error ? err.message : 'Failed to load data')
    }
  }, [notify, selectedPoster, selectedTemplateId])

  useEffect(() => {
    const onUnauth = () => setAuthed(false)
    window.addEventListener('chitposter:unauthorized', onUnauth)
    return () => window.removeEventListener('chitposter:unauthorized', onUnauth)
  }, [])

  useEffect(() => {
    if (authed) {
      loadAll()
    }
  }, [authed, loadAll])

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoginError('')
    try {
      const res = await api.login(username, password)
      setToken(res.access_token)
      setAuthed(true)
    } catch (err) {
      setLoginError(err instanceof Error ? err.message : 'Login failed')
    }
  }

  const handleLogout = () => {
    setToken(null)
    setAuthed(false)
  }

  if (!authed) {
    return (
      <div className="min-h-screen bg-navy-900 flex items-center justify-center p-4">
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          className="w-full max-w-md bg-white rounded-2xl shadow-2xl p-8 space-y-6"
        >
          <div className="flex items-center gap-3">
            <div className="w-11 h-11 rounded-xl bg-emerald-600 text-white flex items-center justify-center shadow">
              <Sparkles className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-slate-900">ChitPoster AI</h1>
              <p className="text-xs text-slate-500">Automated Chit Fund Poster &amp; WhatsApp Studio</p>
            </div>
          </div>

          <form onSubmit={handleLogin} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Username</label>
              <input
                type="text"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500"
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Password</label>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter admin password"
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500"
                required
              />
            </div>
            {loginError && (
              <div className="text-xs text-rose-600 bg-rose-50 border border-rose-200 rounded-lg px-3 py-2">
                {loginError}
              </div>
            )}
            <button
              type="submit"
              className="w-full rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-semibold py-2.5 text-sm shadow transition"
            >
              Sign In to Admin Dashboard
            </button>
          </form>

          <div className="text-xs text-slate-500 bg-slate-50 border border-slate-200 rounded-xl p-3">
            Default local login: <span className="font-semibold text-slate-700">admin</span> /{' '}
            <span className="font-semibold text-slate-700">ChitAdmin@2026</span>
          </div>
        </motion.div>
      </div>
    )
  }

  const activeTemplate = dashboard?.active_template || null
  const editingTemplate = templates.find((t) => t.id === selectedTemplateId) || activeTemplate
  const todaysPosters = dashboard?.todays_posters || []

  const runGenerate = async (sendWa = false) => {
    setBusy('generate')
    try {
      await api.generatePosters(true, sendWa)
      await loadAll()
      notify('ok', sendWa ? 'Generated 5 posters and queued WhatsApp delivery!' : 'Generated 5 poster variations!')
      setTab('studio')
    } catch (err) {
      notify('err', err instanceof Error ? err.message : 'Generation failed')
    } finally {
      setBusy(null)
    }
  }

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault()
    if (uploadFiles.length === 0) return
    setBusy('upload')
    try {
      let lastCreated: PosterTemplate | null = null
      for (let i = 0; i < uploadFiles.length; i++) {
        const file = uploadFiles[i]
        const label = uploadFiles.length > 1 ? `${uploadName} #${i + 1}` : uploadName
        lastCreated = await api.uploadTemplate(file, label, 'Uploaded original chit advertisement')
      }
      if (lastCreated) setSelectedTemplateId(lastCreated.id)
      setUploadFiles([])
      await loadAll()
      notify(
        'ok',
        `Uploaded ${uploadFiles.length} poster${uploadFiles.length > 1 ? 's' : ''}! Mark the Month region on each active poster below.`
      )
    } catch (err) {
      notify('err', err instanceof Error ? err.message : 'Upload failed')
    } finally {
      setBusy(null)
    }
  }

  const navItems: { id: NavTab; label: string; icon: React.ReactNode }[] = [
    { id: 'dashboard', label: 'Dashboard', icon: <LayoutDashboard className="w-4 h-4" /> },
    { id: 'originals', label: 'Original Posters', icon: <ImageIcon className="w-4 h-4" /> },
    { id: 'studio', label: 'Poster Studio', icon: <Palette className="w-4 h-4" /> },
    { id: 'settings', label: 'Automation & WhatsApp', icon: <Settings className="w-4 h-4" /> },
    { id: 'history', label: 'History & Logs', icon: <History className="w-4 h-4" /> },
  ]

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 bg-navy-900 text-slate-100 flex flex-col transition-transform lg:static lg:translate-x-0 ${
          mobileMenu ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="p-5 flex items-center justify-between border-b border-white/10">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-emerald-500 text-white flex items-center justify-center shadow">
              <Sparkles className="w-5 h-5" />
            </div>
            <div>
              <div className="font-bold text-sm tracking-tight">ChitPoster AI</div>
              <div className="text-[11px] text-slate-400">Daily Chit Automation</div>
            </div>
          </div>
          <button onClick={() => setMobileMenu(false)} className="lg:hidden text-slate-400 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 p-3 space-y-1">
          {navItems.map((item) => (
            <button
              key={item.id}
              onClick={() => {
                setTab(item.id)
                setMobileMenu(false)
              }}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition ${
                tab === item.id
                  ? 'bg-emerald-600 text-white shadow-sm'
                  : 'text-slate-300 hover:bg-white/10 hover:text-white'
              }`}
            >
              {item.icon}
              {item.label}
            </button>
          ))}
        </nav>

        <div className="p-4 border-t border-white/10 space-y-3">
          <div className="rounded-xl bg-white/5 p-3 text-xs space-y-1">
            <div className="flex items-center justify-between text-slate-300">
              <span>Mode</span>
              <span
                className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                  dashboard?.demo_mode ? 'bg-amber-500/20 text-amber-300' : 'bg-emerald-500/20 text-emerald-300'
                }`}
              >
                {dashboard?.demo_mode ? 'Demo Mode' : 'Live WhatsApp'}
              </span>
            </div>
            <div className="text-[11px] text-slate-400">IST: {dashboard?.current_time_ist || '—'}</div>
          </div>
          <button
            onClick={handleLogout}
            className="w-full flex items-center justify-center gap-2 rounded-xl border border-white/15 py-2 text-xs font-medium text-slate-300 hover:bg-white/10 transition"
          >
            <LogOut className="w-3.5 h-3.5" /> Sign Out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="bg-white border-b border-slate-200 px-4 lg:px-8 py-3.5 flex items-center justify-between sticky top-0 z-30">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileMenu(true)}
              className="lg:hidden p-2 rounded-lg border border-slate-200 text-slate-700"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div>
              <h2 className="text-base font-semibold text-slate-900 capitalize">
                {navItems.find((n) => n.id === tab)?.label}
              </h2>
              <p className="text-xs text-slate-500">
                100% Original Content Preservation • Dynamic Month &amp; Booked Slots
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <button
              onClick={() => runGenerate(false)}
              disabled={busy === 'generate'}
              className="inline-flex items-center gap-2 rounded-xl border border-emerald-600 text-emerald-700 hover:bg-emerald-50 text-xs sm:text-sm font-semibold px-3.5 py-2 transition disabled:opacity-60"
            >
              <RefreshCw className={`w-4 h-4 ${busy === 'generate' ? 'animate-spin' : ''}`} />
              Generate 5 Variations
            </button>
            <button
              onClick={() => runGenerate(true)}
              disabled={busy === 'generate'}
              className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs sm:text-sm font-semibold px-4 py-2 shadow-sm transition disabled:opacity-60"
            >
              <Send className="w-4 h-4" />
              Generate &amp; Send WhatsApp
            </button>
          </div>
        </header>

        {toast && (
          <div className="px-4 lg:px-8 pt-4">
            <div
              className={`rounded-xl px-4 py-3 text-sm font-medium flex items-center justify-between shadow-sm border ${
                toast.type === 'ok'
                  ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                  : 'bg-rose-50 text-rose-800 border-rose-200'
              }`}
            >
              <span>{toast.msg}</span>
              <button onClick={() => setToast(null)}>
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>
        )}

        <main className="flex-1 p-4 lg:p-8 max-w-7xl w-full mx-auto">
          <AnimatePresence mode="wait">
            <motion.div
              key={tab}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              transition={{ duration: 0.16 }}
              className="space-y-6"
            >
              {/* TAB 1: DASHBOARD */}
              {tab === 'dashboard' && dashboard && (
                <>
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                    <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
                      <div className="flex items-center justify-between text-slate-500 text-xs font-medium">
                        <span>Current Date (IST)</span>
                        <Calendar className="w-4 h-4 text-emerald-600" />
                      </div>
                      <div className="mt-2 text-xl font-bold text-slate-900">{dashboard.current_date_ist}</div>
                      <div className="mt-1 text-xs text-slate-500">{dashboard.current_time_ist}</div>
                    </div>

                    <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
                      <div className="flex items-center justify-between text-slate-500 text-xs font-medium">
                        <span>Campaign Months</span>
                        <Sparkles className="w-4 h-4 text-blue-600" />
                      </div>
                      <div className="mt-2 text-lg font-bold text-slate-900">{dashboard.current_campaign_month}</div>
                      <div className="mt-1 text-xs text-slate-500">Next: {dashboard.next_campaign_month}</div>
                    </div>

                    <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
                      <div className="flex items-center justify-between text-slate-500 text-xs font-medium">
                        <span>Today&apos;s Booked Slots</span>
                        <ShieldCheck className="w-4 h-4 text-emerald-600" />
                      </div>
                      <div className="mt-2 text-2xl font-bold text-emerald-700">{dashboard.booked_slots} Slots</div>
                      <div className="mt-1 text-xs text-slate-500">{dashboard.slot_display_text}</div>
                    </div>

                    <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
                      <div className="flex items-center justify-between text-slate-500 text-xs font-medium">
                        <span>Daily Automation</span>
                        <Clock className="w-4 h-4 text-amber-600" />
                      </div>
                      <div className="mt-2 text-lg font-bold text-slate-900">
                        {dashboard.automation.is_enabled ? `Active (${dashboard.automation.delivery_time})` : 'Paused'}
                      </div>
                      <div className="mt-1 text-xs text-slate-500">
                        WhatsApp: {dashboard.whatsapp_status.is_configured ? 'Configured' : 'Needs Setup'}
                      </div>
                    </div>
                  </div>

                  <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                    <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-4">
                      <div className="flex items-center justify-between">
                        <h3 className="font-semibold text-slate-900 text-sm">Active Original Poster</h3>
                        <button
                          onClick={() => setTab('originals')}
                          className="text-xs font-medium text-emerald-700 hover:underline"
                        >
                          Manage
                        </button>
                      </div>
                      {activeTemplate?.asset ? (
                        <div className="space-y-3">
                          <img
                            src={activeTemplate.asset.image_url}
                            alt={activeTemplate.name}
                            className="w-full max-h-72 object-contain rounded-xl bg-slate-100 border border-slate-200"
                          />
                          <div className="text-xs text-slate-600 flex items-center justify-between">
                            <span className="font-medium text-slate-900">{activeTemplate.name}</span>
                            <span>
                              {activeTemplate.asset.width}×{activeTemplate.asset.height}
                            </span>
                          </div>
                        </div>
                      ) : (
                        <div className="text-center py-8 space-y-3 bg-slate-50 rounded-xl border border-dashed border-slate-300 p-4">
                          <p className="text-xs text-slate-500">No original chit poster uploaded yet.</p>
                          <div className="flex flex-col gap-2">
                            <button
                              onClick={() => setTab('originals')}
                              className="rounded-lg bg-navy-900 text-white text-xs font-semibold py-2 px-3"
                            >
                              Upload Original Poster
                            </button>
                          </div>
                        </div>
                      )}
                    </div>

                    <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-4">
                      <div className="flex items-center justify-between">
                        <div>
                          <h3 className="font-semibold text-slate-900 text-sm">Today&apos;s 5 Generated Variations</h3>
                          <p className="text-xs text-slate-500">
                            Last automation: {dashboard.automation.last_run_status}
                          </p>
                        </div>
                        <button
                          onClick={() => setTab('studio')}
                          className="text-xs font-medium text-emerald-700 hover:underline"
                        >
                          Open Poster Studio
                        </button>
                      </div>

                      {todaysPosters.length === 0 ? (
                        <div className="py-12 text-center bg-slate-50 rounded-xl border border-dashed border-slate-300 space-y-3">
                          <p className="text-sm text-slate-600">No variations generated for {dashboard.current_date_ist} yet.</p>
                          <button
                            onClick={() => runGenerate(false)}
                            disabled={busy === 'generate'}
                            className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 text-white text-xs font-semibold px-4 py-2.5"
                          >
                            <Sparkles className="w-4 h-4" /> Generate 5 Daily Variations
                          </button>
                        </div>
                      ) : (
                        <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
                          {todaysPosters.slice(0, 5).map((p) => (
                            <div
                              key={p.id}
                              onClick={() => {
                                setSelectedPoster(p)
                                setTab('studio')
                              }}
                              className="group cursor-pointer rounded-xl border border-slate-200 overflow-hidden bg-slate-50 hover:border-emerald-500 transition"
                            >
                              <img src={p.image_url} alt={`Variation ${p.variation_number}`} className="w-full h-36 object-cover" />
                              <div className="p-2 text-[11px]">
                                <div className="font-semibold text-slate-800 truncate">
                                  #{p.variation_number} {p.theme?.name}
                                </div>
                                <div className="text-emerald-700 font-medium">{p.validation_status}</div>
                              </div>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                </>
              )}

              {/* TAB 2: ORIGINAL POSTERS & SMART TEMPLATE EDITOR */}
              {tab === 'originals' && (
                <div className="space-y-6">
                  <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                    <form
                      onSubmit={handleUpload}
                      className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-4"
                    >
                      <h3 className="font-semibold text-slate-900 text-sm">Upload Original Chit Poster</h3>
                      <div>
                        <label className="block text-xs font-medium text-slate-600 mb-1">Template Name</label>
                        <input
                          type="text"
                          value={uploadName}
                          onChange={(e) => setUploadName(e.target.value)}
                          className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                          required
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-medium text-slate-600 mb-1">
                          Poster Images (Select 1 or multiple PNG / JPG / WEBP)
                        </label>
                        <input
                          type="file"
                          multiple
                          accept="image/png,image/jpeg,image/webp"
                          onChange={(e) => setUploadFiles(Array.from(e.target.files || []))}
                          className="w-full text-xs text-slate-600 file:mr-3 file:py-2 file:px-3 file:rounded-lg file:border-0 file:bg-slate-100 file:font-semibold"
                          required
                        />
                        {uploadFiles.length > 1 && (
                          <p className="text-[11px] text-emerald-700 mt-1 font-medium">
                            {uploadFiles.length} images selected — all will be active together.
                          </p>
                        )}
                      </div>
                      <button
                        type="submit"
                        disabled={busy === 'upload'}
                        className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-navy-900 hover:bg-navy-800 text-white text-sm font-semibold py-2.5 transition"
                      >
                        <Upload className="w-4 h-4" />
                        {busy === 'upload' ? 'Uploading...' : 'Upload & Backup Original'}
                      </button>
                    </form>

                    <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-3">
                      <div className="flex items-center justify-between">
                        <h3 className="font-semibold text-slate-900 text-sm">
                          Saved Poster Templates ({templates.filter((t) => t.is_active).length} Active)
                        </h3>
                        <span className="text-xs text-slate-500">All active posters generate 5 variations each</span>
                      </div>
                      {templates.length === 0 ? (
                        <p className="text-xs text-slate-500 py-6">No templates uploaded yet.</p>
                      ) : (
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                          {templates.map((t) => (
                            <div
                              key={t.id}
                              onClick={() => setSelectedTemplateId(t.id)}
                              className={`cursor-pointer rounded-xl border p-3 flex gap-3 items-center transition ${
                                selectedTemplateId === t.id
                                  ? 'border-emerald-500 bg-emerald-50/40'
                                  : 'border-slate-200 hover:bg-slate-50'
                              }`}
                            >
                              {t.asset && (
                                <img
                                  src={t.asset.image_url}
                                  alt={t.name}
                                  className="w-16 h-20 object-cover rounded-lg border border-slate-200"
                                />
                              )}
                              <div className="flex-1 min-w-0 space-y-1">
                                <div className="font-semibold text-sm text-slate-900 truncate">{t.name}</div>
                                <div className="text-[11px] text-slate-500">
                                  {t.month_region && t.slot_region ? 'Regions Marked' : 'Needs Region Marking'}
                                </div>
                                <div className="flex items-center gap-2 pt-1">
                                  {t.is_active ? (
                                    <button
                                      type="button"
                                      onClick={async (e) => {
                                        e.stopPropagation()
                                        await api.deactivateTemplate(t.id)
                                        loadAll()
                                      }}
                                      className="text-[11px] px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 font-semibold"
                                    >
                                      Active (Click to Pause)
                                    </button>
                                  ) : (
                                    <button
                                      type="button"
                                      onClick={async (e) => {
                                        e.stopPropagation()
                                        await api.activateTemplate(t.id)
                                        loadAll()
                                      }}
                                      className="text-[11px] px-2 py-0.5 rounded bg-slate-200 text-slate-700 font-semibold"
                                    >
                                      Activate
                                    </button>
                                  )}
                                  <button
                                    type="button"
                                    onClick={async (e) => {
                                      e.stopPropagation()
                                      await api.deleteTemplate(t.id)
                                      if (selectedTemplateId === t.id) setSelectedTemplateId(null)
                                      setSelectedPoster(null)
                                      await loadAll()
                                      notify('ok', 'Template deleted.')
                                    }}
                                    className="text-[11px] p-1 rounded text-rose-600 hover:bg-rose-50"
                                    title="Delete template"
                                  >
                                    <Trash2 className="w-3.5 h-3.5" />
                                  </button>
                                </div>
                              </div>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>

                  {editingTemplate && (
                    <SmartTemplateEditor
                      key={editingTemplate.id}
                      template={editingTemplate}
                      onSave={async (payload) => {
                        await api.updateTemplateRegions(editingTemplate.id, payload)
                        await loadAll()
                        notify('ok', 'Template regions saved! Locked areas will be preserved 100%.')
                      }}
                    />
                  )}
                </div>
              )}

              {/* TAB 3: POSTER STUDIO */}
              {tab === 'studio' && (
                <div className="space-y-6">
                  <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <h3 className="font-semibold text-slate-900">
                        Daily Poster Studio — {dashboard?.current_campaign_month} ({dashboard?.slot_display_text})
                      </h3>
                      <p className="text-xs text-slate-500">
                        Review all 5 variations, inspect validation reports, compare with original, or send to WhatsApp.
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        onClick={() => api.downloadFile('/api/posters/download-all', `ChitPosters_${dashboard?.current_date_ist}.zip`)}
                        disabled={todaysPosters.length === 0}
                        className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold px-3.5 py-2 disabled:opacity-50"
                      >
                        <Download className="w-4 h-4" /> Download All (ZIP)
                      </button>
                      <button
                        onClick={async () => {
                          setBusy('send_all')
                          try {
                            const res = await api.sendAllWhatsApp()
                            await loadAll()
                            notify('ok', `Processed WhatsApp delivery for ${res.sent_count} posters.`)
                          } catch (err) {
                            notify('err', err instanceof Error ? err.message : 'WhatsApp send failed')
                          } finally {
                            setBusy(null)
                          }
                        }}
                        disabled={todaysPosters.length === 0 || busy === 'send_all'}
                        className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold px-4 py-2 shadow-sm disabled:opacity-50"
                      >
                        <Send className="w-4 h-4" /> Send All 5 to WhatsApp
                      </button>
                    </div>
                  </div>

                  {todaysPosters.length === 0 ? (
                    <div className="bg-white rounded-2xl border border-slate-200 p-12 text-center space-y-3">
                      <p className="text-slate-600 text-sm">No posters generated for today yet.</p>
                      <button
                        onClick={() => runGenerate(false)}
                        className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 text-white text-sm font-semibold px-5 py-2.5"
                      >
                        <Sparkles className="w-4 h-4" /> Generate 5 Variations Now
                      </button>
                    </div>
                  ) : (
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
                      {todaysPosters.map((p) => (
                        <div
                          key={p.id}
                          className={`bg-white rounded-2xl border shadow-sm overflow-hidden flex flex-col ${
                            selectedPoster?.id === p.id ? 'border-emerald-500 ring-2 ring-emerald-500/20' : 'border-slate-200'
                          }`}
                        >
                          <div className="relative bg-slate-100 cursor-pointer" onClick={() => setSelectedPoster(p)}>
                            <img src={p.image_url} alt={`Variation ${p.variation_number}`} className="w-full h-56 object-contain" />
                            <span
                              className={`absolute top-2 right-2 px-2 py-0.5 rounded-full text-[10px] font-bold ${
                                p.validation_status === 'passed'
                                  ? 'bg-emerald-600 text-white'
                                  : 'bg-rose-600 text-white'
                              }`}
                            >
                              {p.validation_status === 'passed'
                                ? `${p.validation_report?.preservation_score ?? 100}% Match`
                                : 'Needs Review'}
                            </span>
                          </div>

                          <div className="p-3.5 flex-1 flex flex-col justify-between space-y-3">
                            <div>
                              <div className="text-xs font-bold text-slate-900">
                                #{p.variation_number} • {p.theme?.name}
                              </div>
                              <div className="text-[11px] text-slate-500 mt-0.5">
                                {p.campaign_month} • {p.booked_slots} Slots
                              </div>
                              {p.delivery && (
                                <div className="mt-1 text-[11px] font-medium text-emerald-700">
                                  WhatsApp: {p.delivery.status}
                                </div>
                              )}
                            </div>

                            <div className="grid grid-cols-2 gap-1.5 text-[11px]">
                              <button
                                onClick={() => setSelectedPoster(p)}
                                className="inline-flex items-center justify-center gap-1 rounded-lg border border-slate-200 py-1.5 hover:bg-slate-50 font-medium"
                              >
                                <Eye className="w-3 h-3" /> Compare
                              </button>
                              <button
                                onClick={() => api.downloadFile(p.image_url, `ChitPoster_v${p.variation_number}.png`)}
                                className="inline-flex items-center justify-center gap-1 rounded-lg border border-slate-200 py-1.5 hover:bg-slate-50 font-medium"
                              >
                                <Download className="w-3 h-3" /> Save
                              </button>
                              <button
                                onClick={async () => {
                                  await api.regeneratePoster(p.id)
                                  await loadAll()
                                  notify('ok', `Regenerated variation #${p.variation_number}`)
                                }}
                                className="inline-flex items-center justify-center gap-1 rounded-lg border border-slate-200 py-1.5 hover:bg-slate-50 font-medium"
                              >
                                <RefreshCw className="w-3 h-3" /> Regen
                              </button>
                              <button
                                onClick={async () => {
                                  const res = await api.sendPosterWhatsApp(p.id)
                                  await loadAll()
                                  notify(res.status === 'failed' ? 'err' : 'ok', res.error || `WhatsApp: ${res.status}`)
                                }}
                                className="inline-flex items-center justify-center gap-1 rounded-lg bg-emerald-50 text-emerald-800 border border-emerald-200 py-1.5 hover:bg-emerald-100 font-semibold"
                              >
                                <Send className="w-3 h-3" /> Send
                              </button>
                            </div>

                            <div className="flex items-center justify-between pt-1 border-t border-slate-100 text-[11px]">
                              <span className="text-slate-500 capitalize">Status: {p.approval_status}</span>
                              <div className="flex gap-1.5">
                                <button
                                  onClick={async () => {
                                    await api.approvePoster(p.id)
                                    loadAll()
                                  }}
                                  className="p-1 rounded hover:bg-emerald-50 text-emerald-700"
                                  title="Approve"
                                >
                                  <ThumbsUp className="w-3.5 h-3.5" />
                                </button>
                                <button
                                  onClick={async () => {
                                    await api.rejectPoster(p.id)
                                    loadAll()
                                  }}
                                  className="p-1 rounded hover:bg-rose-50 text-rose-600"
                                  title="Reject"
                                >
                                  <ThumbsDown className="w-3.5 h-3.5" />
                                </button>
                              </div>
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}

                  {selectedPoster && (
                    <div className="space-y-4">
                      {selectedPoster.validation_report?.errors?.length > 0 && (
                        <div className="bg-rose-50 border border-rose-200 rounded-2xl p-4 text-xs text-rose-800 space-y-1">
                          <div className="font-bold flex items-center gap-1.5">
                            <AlertTriangle className="w-4 h-4" /> Validation Engine Alert
                          </div>
                          {selectedPoster.validation_report.errors.map((e, i) => (
                            <div key={i}>• {e}</div>
                          ))}
                        </div>
                      )}
                      {(() => {
                        const origAssetUrl =
                          templates.find((t) => t.id === selectedPoster.template_id)?.asset?.image_url ||
                          activeTemplate?.asset?.image_url
                        return origAssetUrl ? (
                          <ComparisonSlider
                            originalUrl={origAssetUrl}
                            generatedUrl={selectedPoster.image_url}
                            title={`Original Poster vs. Variation #${selectedPoster.variation_number} (${selectedPoster.theme?.name})`}
                          />
                        ) : null
                      })()}
                    </div>
                  )}
                </div>
              )}

              {/* TAB 4: AUTOMATION, CAMPAIGN, SLOTS, THEMES & WHATSAPP */}
              {tab === 'settings' && settings && (
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                  {/* AI Image Engine (Gemini / OpenAI / Local) */}
                  <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <h3 className="font-semibold text-slate-900 flex items-center gap-2">
                          <Sparkles className="w-4 h-4 text-emerald-600" />
                          AI Poster Design Engine (Gemini / ChatGPT / Local)
                        </h3>
                        <p className="text-xs text-slate-500">
                          Send your uploaded poster to Gemini or OpenAI with a strict prompt to change only the background colour, design, and dynamic month(s), or use Local OpenCV.
                        </p>
                      </div>
                      <span
                        className={`text-[11px] px-2.5 py-0.5 rounded-full font-semibold ${
                          settings.ai?.is_configured
                            ? 'bg-emerald-100 text-emerald-800'
                            : 'bg-slate-100 text-slate-600'
                        }`}
                      >
                        {settings.ai?.is_configured ? `Active: ${settings.ai.provider.toUpperCase()}` : 'Using Local OpenCV'}
                      </span>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
                      <div>
                        <label className="block font-medium text-slate-600 mb-1">Image Engine Provider</label>
                        <select
                          value={aiForm.provider}
                          onChange={(e) => {
                            const p = e.target.value as 'gemini' | 'openai' | 'opencv_local'
                            setAiForm({
                              ...aiForm,
                              provider: p,
                              model_name:
                                p === 'gemini'
                                  ? 'gemini-2.0-flash-exp-image-generation'
                                  : p === 'openai'
                                    ? 'gpt-image-1'
                                    : 'opencv_local',
                            })
                          }}
                          className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
                        >
                          <option value="gemini">Google Gemini (Image Edit)</option>
                          <option value="openai">OpenAI / ChatGPT (gpt-image-1)</option>
                          <option value="opencv_local">Local OpenCV + Pillow (No API Key)</option>
                        </select>
                      </div>
                      <div>
                        <label className="block font-medium text-slate-600 mb-1">Model Name</label>
                        <input
                          type="text"
                          value={aiForm.model_name}
                          onChange={(e) => setAiForm({ ...aiForm, model_name: e.target.value })}
                          className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                        />
                      </div>
                      <div>
                        <label className="block font-medium text-slate-600 mb-1">
                          API Key {settings.ai?.has_api_key ? '(Saved & Encrypted)' : ''}
                        </label>
                        <input
                          type="password"
                          placeholder={aiForm.provider === 'opencv_local' ? 'Not needed for Local OpenCV' : 'Paste Gemini or OpenAI API key'}
                          disabled={aiForm.provider === 'opencv_local'}
                          value={aiForm.api_key}
                          onChange={(e) => setAiForm({ ...aiForm, api_key: e.target.value })}
                          className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-50"
                        />
                      </div>
                    </div>

                    <button
                      type="button"
                      onClick={async () => {
                        const res = await api.updateAISettings(aiForm)
                        setAiForm((p) => ({ ...p, api_key: '' }))
                        await loadAll()
                        notify('ok', `AI Engine updated to ${res.provider}!`)
                      }}
                      className="rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold px-4 py-2"
                    >
                      Save AI Engine Settings
                    </button>
                  </div>

                  {/* Daily Automation & Campaign */}
                  <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-4">
                    <h3 className="font-semibold text-slate-900">Daily Automation &amp; Campaign Month</h3>

                    <div className="flex items-center justify-between py-2 border-b border-slate-100">
                      <div>
                        <div className="text-sm font-medium text-slate-800">Enable Daily Automation</div>
                        <div className="text-xs text-slate-500">Auto-generate 5 posters &amp; deliver to WhatsApp</div>
                      </div>
                      <input
                        type="checkbox"
                        checked={settings.automation.is_enabled}
                        onChange={async (e) => {
                          await api.updateAutomation({
                            is_enabled: e.target.checked,
                            delivery_time: settings.automation.delivery_time,
                            timezone: settings.automation.timezone,
                          })
                          loadAll()
                        }}
                        className="w-4 h-4 accent-emerald-600"
                      />
                    </div>

                    <div className="grid grid-cols-2 gap-3">
                      <div>
                        <label className="block text-xs font-medium text-slate-600 mb-1">Delivery Time</label>
                        <input
                          type="time"
                          value={settings.automation.delivery_time}
                          onChange={async (e) => {
                            await api.updateAutomation({
                              is_enabled: settings.automation.is_enabled,
                              delivery_time: e.target.value,
                              timezone: settings.automation.timezone,
                            })
                            loadAll()
                          }}
                          className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-medium text-slate-600 mb-1">Timezone</label>
                        <input
                          type="text"
                          value={settings.automation.timezone}
                          readOnly
                          className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-600"
                        />
                      </div>
                    </div>

                    <div className="space-y-2 pt-2 border-t border-slate-100">
                      <label className="flex items-center justify-between text-sm">
                        <span>Current Month Campaign ({dashboard?.current_campaign_month})</span>
                        <input
                          type="checkbox"
                          checked={settings.campaign.enable_current_month}
                          onChange={async (e) => {
                            await api.updateCampaign({ enable_current_month: e.target.checked })
                            loadAll()
                          }}
                          className="w-4 h-4 accent-emerald-600"
                        />
                      </label>
                      <label className="flex items-center justify-between text-sm">
                        <span>Next Month Campaign ({dashboard?.next_campaign_month})</span>
                        <input
                          type="checkbox"
                          checked={settings.campaign.enable_next_month}
                          onChange={async (e) => {
                            await api.updateCampaign({ enable_next_month: e.target.checked })
                            loadAll()
                          }}
                          className="w-4 h-4 accent-emerald-600"
                        />
                      </label>
                      <label className="flex items-center justify-between text-sm">
                        <span>Require Manual Approval Before WhatsApp</span>
                        <input
                          type="checkbox"
                          checked={settings.campaign.require_manual_approval}
                          onChange={async (e) => {
                            await api.updateCampaign({ require_manual_approval: e.target.checked })
                            loadAll()
                          }}
                          className="w-4 h-4 accent-emerald-600"
                        />
                      </label>
                      <label className="flex items-center justify-between text-sm">
                        <span>Demo Mode (Simulate WhatsApp Delivery)</span>
                        <input
                          type="checkbox"
                          checked={settings.campaign.demo_mode}
                          onChange={async (e) => {
                            await api.updateCampaign({ demo_mode: e.target.checked })
                            loadAll()
                          }}
                          className="w-4 h-4 accent-amber-600"
                        />
                      </label>
                    </div>
                  </div>

                  {/* WhatsApp Business Cloud API */}
                  <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-4">
                    <div className="flex items-center justify-between">
                      <h3 className="font-semibold text-slate-900 flex items-center gap-2">
                        <MessageSquare className="w-4 h-4 text-emerald-600" />
                        Meta WhatsApp Cloud API
                      </h3>
                      <span className="text-[11px] px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 flex items-center gap-1">
                        <Lock className="w-3 h-3" /> Encrypted Backend Storage
                      </span>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                      <div>
                        <label className="block font-medium text-slate-600 mb-1">Owner WhatsApp Number (with country code)</label>
                        <input
                          type="text"
                          placeholder="919876543210"
                          value={waForm.owner_whatsapp_number}
                          onChange={(e) => setWaForm({ ...waForm, owner_whatsapp_number: e.target.value })}
                          className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                        />
                      </div>
                      <div>
                        <label className="block font-medium text-slate-600 mb-1">Phone Number ID</label>
                        <input
                          type="text"
                          value={waForm.phone_number_id}
                          onChange={(e) => setWaForm({ ...waForm, phone_number_id: e.target.value })}
                          className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                        />
                      </div>
                      <div>
                        <label className="block font-medium text-slate-600 mb-1">Business Account ID</label>
                        <input
                          type="text"
                          value={waForm.business_account_id}
                          onChange={(e) => setWaForm({ ...waForm, business_account_id: e.target.value })}
                          className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                        />
                      </div>
                      <div>
                        <label className="block font-medium text-slate-600 mb-1">
                          Permanent Access Token {settings.whatsapp.has_access_token ? '(Saved)' : ''}
                        </label>
                        <input
                          type="password"
                          placeholder="Paste new Meta token to update"
                          value={waForm.access_token}
                          onChange={(e) => setWaForm({ ...waForm, access_token: e.target.value })}
                          className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                        />
                      </div>
                    </div>

                    <div className="flex flex-wrap gap-2 pt-2">
                      <button
                        type="button"
                        onClick={async () => {
                          await api.updateWhatsAppConfig(waForm)
                          setWaForm((p) => ({ ...p, access_token: '' }))
                          await loadAll()
                          notify('ok', 'WhatsApp credentials encrypted and saved!')
                        }}
                        className="rounded-xl bg-navy-900 text-white text-xs font-semibold px-4 py-2"
                      >
                        Save WhatsApp Settings
                      </button>
                      <button
                        type="button"
                        onClick={async () => {
                          const res = await api.testWhatsApp(waForm.owner_whatsapp_number)
                          await loadAll()
                          notify(res.success ? 'ok' : 'err', res.success ? `Test sent (${res.mode}): ${res.message_id}` : res.error || 'Test failed')
                        }}
                        className="rounded-xl border border-emerald-600 text-emerald-700 text-xs font-semibold px-4 py-2 hover:bg-emerald-50"
                      >
                        Send Test Message
                      </button>
                    </div>
                  </div>

                  {/* Booked Slot Rules */}
                  <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-3">
                    <h3 className="font-semibold text-slate-900">Booked Slot Rules (1–31 Days)</h3>
                    <div className="space-y-2">
                      {settings.slots.map((rule, idx) => (
                        <div key={idx} className="grid grid-cols-4 gap-2 items-center text-xs bg-slate-50 p-2.5 rounded-xl border border-slate-200">
                          <span className="font-medium text-slate-800 truncate">{rule.name}</span>
                          <span>
                            Days {rule.min_day}–{rule.max_day}
                          </span>
                          <input
                            type="number"
                            value={rule.booked_slots}
                            onChange={(e) => {
                              const next = [...settings.slots]
                              next[idx] = { ...rule, booked_slots: Number(e.target.value) }
                              setSettings({ ...settings, slots: next })
                            }}
                            className="rounded-lg border border-slate-300 px-2 py-1 text-sm"
                          />
                          <span className="text-slate-500">slots</span>
                        </div>
                      ))}
                    </div>
                    <button
                      type="button"
                      onClick={async () => {
                        await api.updateSlots(settings.slots)
                        await loadAll()
                        notify('ok', 'Booked slot rules updated!')
                      }}
                      className="rounded-xl bg-emerald-600 text-white text-xs font-semibold px-4 py-2"
                    >
                      Save Slot Rules
                    </button>
                  </div>

                  {/* 5 Daily Colour Themes */}
                  <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-3">
                    <h3 className="font-semibold text-slate-900">5 Daily Colour &amp; Pattern Themes</h3>
                    <div className="space-y-2.5">
                      {themes.map((t) => (
                        <div key={t.id} className="flex flex-wrap items-center justify-between gap-2 bg-slate-50 p-2.5 rounded-xl border border-slate-200 text-xs">
                          <div className="flex items-center gap-2.5 min-w-0">
                            <div className="flex -space-x-1">
                              <span className="w-5 h-5 rounded-full border border-white" style={{ backgroundColor: t.primary_color }} />
                              <span className="w-5 h-5 rounded-full border border-white" style={{ backgroundColor: t.secondary_color }} />
                              <span className="w-5 h-5 rounded-full border border-white" style={{ backgroundColor: t.accent_color }} />
                            </div>
                            <div className="font-semibold text-slate-800 truncate">{t.name}</div>
                          </div>
                          <div className="flex items-center gap-1.5">
                            <select
                              value={t.pattern_style}
                              onChange={async (e) => {
                                await api.updateTheme(t.id, { pattern_style: e.target.value })
                                loadAll()
                              }}
                              className="rounded-lg border border-slate-300 bg-white px-2 py-1 text-[11px]"
                              title="Pattern style"
                            >
                              <option value="art_deco_frame">Art Deco Frame</option>
                              <option value="geometric_grid">Geometric Grid</option>
                              <option value="radial_mandala">Radial Mandala</option>
                              <option value="diagonal_stripes">Diagonal Stripes</option>
                              <option value="wave_ribbon">Wave Ribbon</option>
                            </select>
                            <input
                              type="color"
                              value={t.primary_color}
                              onChange={async (e) => {
                                await api.updateTheme(t.id, { primary_color: e.target.value })
                                loadAll()
                              }}
                              title="Primary background colour"
                              className="w-7 h-7 rounded cursor-pointer border-0"
                            />
                            <input
                              type="color"
                              value={t.secondary_color}
                              onChange={async (e) => {
                                await api.updateTheme(t.id, { secondary_color: e.target.value })
                                loadAll()
                              }}
                              title="Secondary gradient colour"
                              className="w-7 h-7 rounded cursor-pointer border-0"
                            />
                            <input
                              type="color"
                              value={t.accent_color}
                              onChange={async (e) => {
                                await api.updateTheme(t.id, { accent_color: e.target.value })
                                loadAll()
                              }}
                              title="Accent & border colour"
                              className="w-7 h-7 rounded cursor-pointer border-0"
                            />
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}

              {/* TAB 5: HISTORY & WHATSAPP LOGS */}
              {tab === 'history' && (
                <div className="space-y-6">
                  <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm overflow-x-auto">
                    <h3 className="font-semibold text-slate-900 mb-3">Generated Poster History</h3>
                    <table className="w-full text-left text-xs">
                      <thead className="bg-slate-50 text-slate-600 uppercase">
                        <tr>
                          <th className="p-2.5">Date</th>
                          <th className="p-2.5">Campaign Month</th>
                          <th className="p-2.5">Slots</th>
                          <th className="p-2.5">Theme</th>
                          <th className="p-2.5">Validation</th>
                          <th className="p-2.5">WhatsApp</th>
                          <th className="p-2.5">Download</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {history.map((p) => (
                          <tr key={p.id}>
                            <td className="p-2.5 font-medium">{p.run_date}</td>
                            <td className="p-2.5">{p.campaign_month}</td>
                            <td className="p-2.5">{p.booked_slots}</td>
                            <td className="p-2.5">
                              #{p.variation_number} {p.theme?.name}
                            </td>
                            <td className="p-2.5">
                              {p.validation_status === 'passed' ? (
                                <span className="inline-flex items-center gap-1 text-emerald-700 font-semibold">
                                  <CheckCircle2 className="w-3.5 h-3.5" /> Passed
                                </span>
                              ) : (
                                <span className="inline-flex items-center gap-1 text-rose-600 font-semibold">
                                  <XCircle className="w-3.5 h-3.5" /> {p.validation_status}
                                </span>
                              )}
                            </td>
                            <td className="p-2.5">{p.delivery?.status || '—'}</td>
                            <td className="p-2.5">
                              <button
                                onClick={() => api.downloadFile(p.image_url, `ChitPoster_${p.run_date}_v${p.variation_number}.png`)}
                                className="text-emerald-700 hover:underline font-semibold"
                              >
                                Download
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>

                  <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm overflow-x-auto">
                    <h3 className="font-semibold text-slate-900 mb-3">WhatsApp Delivery Logs</h3>
                    <table className="w-full text-left text-xs">
                      <thead className="bg-slate-50 text-slate-600 uppercase">
                        <tr>
                          <th className="p-2.5">Date</th>
                          <th className="p-2.5">Recipient</th>
                          <th className="p-2.5">Message ID</th>
                          <th className="p-2.5">Status</th>
                          <th className="p-2.5">Type</th>
                          <th className="p-2.5">Error</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {waLogs.map((l) => (
                          <tr key={l.id}>
                            <td className="p-2.5">{l.run_date}</td>
                            <td className="p-2.5">{l.recipient_number}</td>
                            <td className="p-2.5 font-mono text-[11px]">{l.message_id || '—'}</td>
                            <td className="p-2.5 font-semibold capitalize">{l.status}</td>
                            <td className="p-2.5">{l.is_test ? 'Test' : 'Poster'}</td>
                            <td className="p-2.5 text-rose-600">{l.error_message || '—'}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </motion.div>
          </AnimatePresence>
        </main>
      </div>
    </div>
  )
}
