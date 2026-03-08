import { useState } from 'react'
import { X, ChevronDown, Loader2 } from 'lucide-react'

// ── StatCard ───────────────────────────────────────────────
export function StatCard({ label, value, delta, deltaUp, accent = '#00e5ff', icon: Icon }) {
  return (
    <div className="stat-card animate-fade-up group">
      <div
        className="absolute top-0 right-0 w-16 h-16 rounded-bl-full opacity-10"
        style={{ background: accent }}
      />
      {Icon && (
        <div className="w-8 h-8 rounded-lg flex items-center justify-center mb-3"
             style={{ background: `${accent}18` }}>
          <Icon size={16} style={{ color: accent }} />
        </div>
      )}
      <div className="text-[11px] font-mono text-muted uppercase tracking-[1.5px] mb-2">{label}</div>
      <div className="text-3xl font-black tracking-tight" style={{ color: accent }}>{value ?? '—'}</div>
      {delta && (
        <div className={`text-xs font-mono mt-1.5 flex items-center gap-1
                         ${deltaUp ? 'text-green' : 'text-red'}`}>
          {deltaUp ? '↑' : '↓'} {delta}
        </div>
      )}
    </div>
  )
}

// ── ProgressBar ────────────────────────────────────────────
export function ProgressBar({ value = 0, max = 100, color = '#00e5ff', className = '' }) {
  const pct = Math.min(100, (value / max) * 100)
  return (
    <div className={`h-1 bg-border rounded-full overflow-hidden ${className}`}>
      <div className="h-full rounded-full transition-all duration-700"
           style={{ width: `${pct}%`, background: color }} />
    </div>
  )
}

// ── Toggle ─────────────────────────────────────────────────
export function Toggle({ checked, onChange }) {
  return (
    <button
      onClick={() => onChange(!checked)}
      className={`relative w-9 h-5 rounded-full transition-colors duration-200
                  ${checked ? 'bg-accent' : 'bg-border'}`}
    >
      <span className={`absolute top-0.5 left-0.5 w-4 h-4 rounded-full bg-white shadow
                         transition-transform duration-200
                         ${checked ? 'translate-x-4' : 'translate-x-0'}`} />
    </button>
  )
}

// ── Badge ──────────────────────────────────────────────────
export function Badge({ children, color = 'blue' }) {
  const cls = {
    green:  'badge-green',
    red:    'badge-red',
    blue:   'badge-blue',
    yellow: 'badge-yellow',
    purple: 'badge-purple',
  }
  return <span className={cls[color] || cls.blue}>{children}</span>
}

// ── Modal ──────────────────────────────────────────────────
export function Modal({ open, onClose, title, children, wide = false }) {
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={onClose} />
      <div className={`relative bg-surface border border-border rounded-2xl shadow-2xl
                        ${wide ? 'w-full max-w-2xl' : 'w-full max-w-md'} animate-fade-up`}>
        <div className="flex items-center justify-between p-5 border-b border-border">
          <h2 className="font-black text-base">{title}</h2>
          <button onClick={onClose} className="text-muted hover:text-[#e8eaf0] transition-colors">
            <X size={18} />
          </button>
        </div>
        <div className="p-5">{children}</div>
      </div>
    </div>
  )
}

// ── FormField ──────────────────────────────────────────────
export function FormField({ label, children }) {
  return (
    <div className="mb-4">
      <label className="block text-[11px] font-mono text-muted uppercase tracking-[1.5px] mb-1.5">
        {label}
      </label>
      {children}
    </div>
  )
}

// ── Select ─────────────────────────────────────────────────
export function Select({ value, onChange, options = [], placeholder }) {
  return (
    <select
      value={value}
      onChange={e => onChange(e.target.value)}
      className="input appearance-none pr-8"
      style={{ backgroundImage: 'none' }}
    >
      {placeholder && <option value="">{placeholder}</option>}
      {options.map(o => (
        <option key={o.value} value={o.value} className="bg-surface2">
          {o.label}
        </option>
      ))}
    </select>
  )
}

// ── Spinner ────────────────────────────────────────────────
export function Spinner({ size = 20 }) {
  return <Loader2 size={size} className="animate-spin text-accent" />
}

// ── Empty state ────────────────────────────────────────────
export function Empty({ icon: Icon, text, action }) {
  return (
    <div className="flex flex-col items-center justify-center py-16 text-center">
      {Icon && (
        <div className="w-14 h-14 rounded-2xl bg-surface2 border border-border
                         flex items-center justify-center mb-4">
          <Icon size={24} className="text-muted" />
        </div>
      )}
      <p className="text-muted text-sm font-mono">{text}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

// ── MiniSparkline ──────────────────────────────────────────
export function Sparkline({ data = [], color = '#00e5ff', height = 32 }) {
  const max = Math.max(...data, 1)
  return (
    <div className="flex items-end gap-0.5" style={{ height }}>
      {data.map((v, i) => (
        <div
          key={i}
          className="flex-1 rounded-sm transition-all"
          style={{
            height: `${(v / max) * 100}%`,
            minHeight: 3,
            background: color,
            opacity: 0.5 + (i / data.length) * 0.5,
          }}
        />
      ))}
    </div>
  )
}
