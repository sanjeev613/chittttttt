import React, { useState } from 'react'
import { Columns, SlidersHorizontal } from 'lucide-react'

interface Props {
  originalUrl: string
  generatedUrl: string
  title?: string
}

export const ComparisonSlider: React.FC<Props> = ({ originalUrl, generatedUrl, title }) => {
  const [mode, setMode] = useState<'side_by_side' | 'slider'>('side_by_side')
  const [splitPct, setSplitPct] = useState(50)

  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-semibold text-slate-900">
            {title || 'Visual Content Preservation Check'}
          </h3>
          <p className="text-xs text-slate-500">
            Verify that original text, amounts, logos, and contact numbers remain 100% unchanged.
          </p>
        </div>
        <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-1">
          <button
            type="button"
            onClick={() => setMode('side_by_side')}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition ${
              mode === 'side_by_side' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600'
            }`}
          >
            <Columns className="w-3.5 h-3.5" /> Side-by-Side
          </button>
          <button
            type="button"
            onClick={() => setMode('slider')}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition ${
              mode === 'slider' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600'
            }`}
          >
            <SlidersHorizontal className="w-3.5 h-3.5" /> Drag Slider
          </button>
        </div>
      </div>

      {mode === 'side_by_side' ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="space-y-2">
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">Original Poster</div>
            <div className="bg-slate-100 rounded-xl p-3 border border-slate-200 flex justify-center">
              <img src={originalUrl} alt="Original Poster" className="max-h-[460px] w-auto rounded-lg shadow" />
            </div>
          </div>
          <div className="space-y-2">
            <div className="text-xs font-semibold uppercase tracking-wider text-emerald-700">Generated Poster</div>
            <div className="bg-slate-100 rounded-xl p-3 border border-emerald-200 flex justify-center">
              <img src={generatedUrl} alt="Generated Poster" className="max-h-[460px] w-auto rounded-lg shadow" />
            </div>
          </div>
        </div>
      ) : (
        <div className="space-y-3">
          <div className="relative mx-auto max-w-md overflow-hidden rounded-xl border border-slate-200 bg-slate-100 select-none">
            <img src={generatedUrl} alt="Generated Poster" className="w-full h-auto block" />
            <div
              className="absolute inset-0 overflow-hidden"
              style={{ clipPath: `inset(0 ${100 - splitPct}% 0 0)` }}
            >
              <img src={originalUrl} alt="Original Poster" className="w-full h-auto block" />
            </div>
            <div
              className="absolute top-0 bottom-0 w-0.5 bg-emerald-500 shadow"
              style={{ left: `${splitPct}%` }}
            />
            <span className="absolute top-3 left-3 bg-slate-900/80 text-white text-[10px] font-semibold px-2 py-0.5 rounded">
              Original
            </span>
            <span className="absolute top-3 right-3 bg-emerald-700/90 text-white text-[10px] font-semibold px-2 py-0.5 rounded">
              Generated
            </span>
          </div>
          <div className="max-w-md mx-auto flex items-center gap-3">
            <span className="text-xs text-slate-500">Original</span>
            <input
              type="range"
              min={0}
              max={100}
              value={splitPct}
              onChange={(e) => setSplitPct(Number(e.target.value))}
              className="w-full accent-emerald-600"
            />
            <span className="text-xs text-emerald-700 font-medium">Generated</span>
          </div>
        </div>
      )}
    </div>
  )
}
