import React, { useRef, useState } from 'react'
import { Calendar, Hash, Lock, Save, Trash2 } from 'lucide-react'
import type { PosterTemplate, RegionBox } from '../types'

interface Props {
  template: PosterTemplate
  onSave: (payload: {
    background_mask_mode: string
    month_region: RegionBox | null
    slot_region: RegionBox | null
    protected_regions: RegionBox[]
  }) => Promise<void>
}

type DrawTool = 'month' | 'slot' | 'protected'

export const SmartTemplateEditor: React.FC<Props> = ({ template, onSave }) => {
  const imgRef = useRef<HTMLImageElement | null>(null)
  const [tool, setTool] = useState<DrawTool>('month')
  const [maskMode, setMaskMode] = useState<string>(template.background_mask_mode || 'border_color')
  const [monthRegion, setMonthRegion] = useState<RegionBox | null>(template.month_region)
  const [slotRegion, setSlotRegion] = useState<RegionBox | null>(template.slot_region)
  const [protectedRegions, setProtectedRegions] = useState<RegionBox[]>(template.protected_regions || [])
  const [saving, setSaving] = useState(false)

  const [dragStart, setDragStart] = useState<{ x: number; y: number } | null>(null)
  const [dragCurrent, setDragCurrent] = useState<{ x: number; y: number } | null>(null)

  const naturalW = template.asset?.width || 1080
  const naturalH = template.asset?.height || 1350

  const toNaturalCoords = (clientX: number, clientY: number) => {
    const el = imgRef.current
    if (!el) return { x: 0, y: 0 }
    const rect = el.getBoundingClientRect()
    const scaleX = naturalW / rect.width
    const scaleY = naturalH / rect.height
    return {
      x: Math.max(0, Math.min(naturalW, Math.round((clientX - rect.left) * scaleX))),
      y: Math.max(0, Math.min(naturalH, Math.round((clientY - rect.top) * scaleY))),
    }
  }

  const handleMouseDown = (e: React.MouseEvent) => {
    e.preventDefault()
    const pt = toNaturalCoords(e.clientX, e.clientY)
    setDragStart(pt)
    setDragCurrent(pt)
  }

  const handleMouseMove = (e: React.MouseEvent) => {
    if (!dragStart) return
    setDragCurrent(toNaturalCoords(e.clientX, e.clientY))
  }

  const handleMouseUp = () => {
    if (!dragStart || !dragCurrent) return
    const x = Math.min(dragStart.x, dragCurrent.x)
    const y = Math.min(dragStart.y, dragCurrent.y)
    const w = Math.abs(dragCurrent.x - dragStart.x)
    const h = Math.abs(dragCurrent.y - dragStart.y)
    setDragStart(null)
    setDragCurrent(null)

    if (w < 20 || h < 15) return

    const box: RegionBox = {
      x,
      y,
      w,
      h,
      font_color: '#FFFFFF',
      bg_color: 'auto',
      align: 'center',
    }
    if (tool === 'month') {
      setMonthRegion(box)
    } else if (tool === 'slot') {
      setSlotRegion(box)
    } else {
      setProtectedRegions((prev) => [...prev, { ...box, name: `Locked Area ${prev.length + 1}` }])
    }
  }

  const handleSave = async () => {
    setSaving(true)
    try {
      await onSave({
        background_mask_mode: maskMode,
        month_region: monthRegion,
        slot_region: slotRegion,
        protected_regions: protectedRegions,
      })
    } finally {
      setSaving(false)
    }
  }

  const pct = (val: number, total: number) => `${(val / total) * 100}%`

  const draftBox =
    dragStart && dragCurrent
      ? {
          x: Math.min(dragStart.x, dragCurrent.x),
          y: Math.min(dragStart.y, dragCurrent.y),
          w: Math.abs(dragCurrent.x - dragStart.x),
          h: Math.abs(dragCurrent.y - dragStart.y),
        }
      : null

  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-semibold text-slate-900">Smart Poster Template Editor</h3>
          <p className="text-xs text-slate-500">
            Click and drag on the poster to mark editable Month &amp; Booked Slot regions. Everything else stays locked.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setTool('month')}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
              tool === 'month'
                ? 'bg-blue-600 text-white border-blue-600 shadow-sm'
                : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
            }`}
          >
            <Calendar className="w-3.5 h-3.5" /> Mark Month Text
          </button>
          <button
            type="button"
            onClick={() => setTool('slot')}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
              tool === 'slot'
                ? 'bg-emerald-600 text-white border-emerald-600 shadow-sm'
                : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
            }`}
          >
            <Hash className="w-3.5 h-3.5" /> Mark Booked Slots
          </button>
          <button
            type="button"
            onClick={() => setTool('protected')}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
              tool === 'protected'
                ? 'bg-amber-600 text-white border-amber-600 shadow-sm'
                : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
            }`}
          >
            <Lock className="w-3.5 h-3.5" /> Lock Logo / Photo
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 flex justify-center bg-slate-100 rounded-xl p-4 border border-slate-200">
          <div
            className="relative select-none cursor-crosshair inline-block max-w-full shadow-md"
            onMouseDown={handleMouseDown}
            onMouseMove={handleMouseMove}
            onMouseUp={handleMouseUp}
          >
            {template.asset && (
              <img
                ref={imgRef}
                src={template.asset.image_url}
                alt={template.name}
                draggable={false}
                className="max-h-[540px] w-auto rounded-lg block"
              />
            )}

            {monthRegion && (
              <div
                style={{
                  left: pct(monthRegion.x, naturalW),
                  top: pct(monthRegion.y, naturalH),
                  width: pct(monthRegion.w, naturalW),
                  height: pct(monthRegion.h, naturalH),
                }}
                className="absolute border-2 border-blue-500 bg-blue-500/20 rounded pointer-events-none"
              >
                <span className="absolute -top-5 left-0 bg-blue-600 text-white text-[10px] font-semibold px-1.5 py-0.5 rounded">
                  Month Region
                </span>
              </div>
            )}

            {slotRegion && (
              <div
                style={{
                  left: pct(slotRegion.x, naturalW),
                  top: pct(slotRegion.y, naturalH),
                  width: pct(slotRegion.w, naturalW),
                  height: pct(slotRegion.h, naturalH),
                }}
                className="absolute border-2 border-emerald-500 bg-emerald-500/20 rounded pointer-events-none"
              >
                <span className="absolute -top-5 left-0 bg-emerald-600 text-white text-[10px] font-semibold px-1.5 py-0.5 rounded">
                  Booked Slots
                </span>
              </div>
            )}

            {protectedRegions.map((reg, idx) => (
              <div
                key={idx}
                style={{
                  left: pct(reg.x, naturalW),
                  top: pct(reg.y, naturalH),
                  width: pct(reg.w, naturalW),
                  height: pct(reg.h, naturalH),
                }}
                className="absolute border-2 border-amber-500 bg-amber-400/15 rounded pointer-events-none"
              >
                <span className="absolute -top-5 left-0 bg-amber-600 text-white text-[10px] font-semibold px-1.5 py-0.5 rounded">
                  Locked #{idx + 1}
                </span>
              </div>
            ))}

            {draftBox && (
              <div
                style={{
                  left: pct(draftBox.x, naturalW),
                  top: pct(draftBox.y, naturalH),
                  width: pct(draftBox.w, naturalW),
                  height: pct(draftBox.h, naturalH),
                }}
                className="absolute border-2 border-dashed border-slate-900 bg-white/30 pointer-events-none"
              />
            )}
          </div>
        </div>

        <div className="space-y-4">
          <div className="bg-slate-50 rounded-xl p-4 border border-slate-200 space-y-3">
            <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider">
              Background Mask Strategy
            </label>
            <select
              value={maskMode}
              onChange={(e) => setMaskMode(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800"
            >
              <option value="border_color">All Matching Background Colour (Recommended)</option>
              <option value="outer_frame">Outer Frame Flood-Fill</option>
            </select>
            <p className="text-xs text-slate-500">
              Replaces the background colour across the poster while protecting all text, tables, logos, and photos.
            </p>
          </div>

          <div className="bg-slate-50 rounded-xl p-4 border border-slate-200 space-y-2.5 text-xs">
            <div className="font-semibold text-slate-700 uppercase tracking-wider">Marked Regions &amp; Font Sizes</div>
            <div className="py-1.5 border-b border-slate-200 space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="text-blue-700 font-medium">Month Region</span>
                <span className="text-slate-600">
                  {monthRegion ? `${monthRegion.w}×${monthRegion.h} @ (${monthRegion.x},${monthRegion.y})` : 'Not marked'}
                </span>
              </div>
              {monthRegion && (
                <div className="flex items-center gap-2">
                  <label className="text-slate-500">Font Size (px):</label>
                  <input
                    type="number"
                    min={12}
                    max={140}
                    value={monthRegion.font_size || Math.max(18, Math.round(monthRegion.h * 0.55))}
                    onChange={(e) => setMonthRegion({ ...monthRegion, font_size: Number(e.target.value) })}
                    className="w-20 rounded border border-slate-300 px-2 py-1 text-xs bg-white"
                  />
                  <input
                    type="color"
                    value={monthRegion.font_color || '#FFFFFF'}
                    onChange={(e) => setMonthRegion({ ...monthRegion, font_color: e.target.value })}
                    title="Month font colour"
                    className="w-7 h-6 rounded border-0 cursor-pointer"
                  />
                </div>
              )}
            </div>
            <div className="py-1.5 border-b border-slate-200 space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="text-emerald-700 font-medium">Slot Region (Optional)</span>
                <div className="flex items-center gap-2">
                  <span className="text-slate-600">
                    {slotRegion ? `${slotRegion.w}×${slotRegion.h} @ (${slotRegion.x},${slotRegion.y})` : 'Month-only'}
                  </span>
                  {slotRegion && (
                    <button
                      type="button"
                      onClick={() => setSlotRegion(null)}
                      className="text-rose-500 hover:text-rose-700"
                      title="Clear slot region"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  )}
                </div>
              </div>
              {slotRegion && (
                <div className="flex items-center gap-2">
                  <label className="text-slate-500">Font Size (px):</label>
                  <input
                    type="number"
                    min={12}
                    max={140}
                    value={slotRegion.font_size || Math.max(18, Math.round(slotRegion.h * 0.55))}
                    onChange={(e) => setSlotRegion({ ...slotRegion, font_size: Number(e.target.value) })}
                    className="w-20 rounded border border-slate-300 px-2 py-1 text-xs bg-white"
                  />
                  <input
                    type="color"
                    value={slotRegion.font_color || '#FFFFFF'}
                    onChange={(e) => setSlotRegion({ ...slotRegion, font_color: e.target.value })}
                    title="Slot font colour"
                    className="w-7 h-6 rounded border-0 cursor-pointer"
                  />
                </div>
              )}
            </div>
            <div className="space-y-1.5 pt-1">
              <div className="text-amber-700 font-medium">Locked Regions ({protectedRegions.length})</div>
              {protectedRegions.map((r, i) => (
                <div key={i} className="flex items-center justify-between bg-white px-2.5 py-1.5 rounded border border-slate-200">
                  <span className="truncate">{r.name || `Locked #${i + 1}`}</span>
                  <button
                    type="button"
                    onClick={() => setProtectedRegions((prev) => prev.filter((_, idx) => idx !== i))}
                    className="text-rose-500 hover:text-rose-700"
                    title="Remove locked region"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </div>

          <button
            type="button"
            disabled={saving}
            onClick={handleSave}
            className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-semibold py-2.5 px-4 text-sm shadow-sm transition disabled:opacity-60"
          >
            <Save className="w-4 h-4" />
            {saving ? 'Saving Regions...' : 'Save Template Regions'}
          </button>
        </div>
      </div>
    </div>
  )
}
