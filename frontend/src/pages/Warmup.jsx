import { useEffect, useState, useCallback } from 'react'
import {
  Flame, CheckCircle2, AlertTriangle, WifiOff, RefreshCw,
  Play, Settings, Plus, ChevronRight, Shield, Zap, Clock
} from 'lucide-react'
import toast from 'react-hot-toast'
import axios from 'axios'
import { Layout, Topbar } from '../components/layout/Layout'
import { Badge, Modal, FormField, ProgressBar, Spinner, Empty } from '../components/ui'
import { useWebSocket } from '../hooks/useWebSocket'

const api = axios.create({ baseURL: '/api' })

const STATUS_META = {
  active:   { label: 'Активен',  color: '#00ff9d', icon: CheckCircle2,  badgeColor: 'green'  },
  warming:  { label: 'Прогрев',  color: '#ffd32a', icon: Flame,         badgeColor: 'yellow' },
  limited:  { label: 'Лимит',   color: '#ff6b35', icon: AlertTriangle,  badgeColor: 'yellow' },
  banned:   { label: 'Бан',     color: '#ff4757', icon: WifiOff,        badgeColor: 'red'    },
  offline:  { label: 'Офлайн',  color: '#5a5f72', icon: WifiOff,        badgeColor: 'purple' },
}

const NICHES = [
  { id: 'crypto',    label: '₿ Крипта',    color: '#00e5ff' },
  { id: 'gambling',  label: '🎰 Гемблинг',  color: '#ff6b35' },
  { id: 'arbitrage', label: '📊 Арбитраж',  color: '#00ff9d' },
  { id: 'finance',   label: '💰 Финансы',   color: '#ffd32a' },
  { id: 'nutra',     label: '💊 Нутра',     color: '#a78bfa' },
  { id: 'general',   label: '🌐 Общее',     color: '#5a5f72' },
]

const DAY_LABELS = {
  0: { label: 'Старт',   desc: 'Читаем каналы, подписываемся' },
  1: { label: 'День 1',  desc: 'Каналы + первые реакции' },
  2: { label: 'День 2',  desc: 'Активные реакции, чтение' },
  3: { label: 'День 3',  desc: 'Чаты, комментарии' },
  4: { label: 'День 4',  desc: 'Полная активность' },
  5: { label: 'Готов ✓', desc: 'Аккаунт прогрет' },
}

function WarmupBar({ day }) {
  const max = 5
  const pct = Math.min(100, (day / max) * 100)
  const color = day >= 5 ? '#00ff9d' : day >= 3 ? '#ffd32a' : '#00e5ff'
  return (
    <div className="relative h-2 bg-border rounded-full overflow-hidden">
      <div
        className="h-full rounded-full transition-all duration-700"
        style={{ width: `${pct}%`, background: color }}
      />
    </div>
  )
}

function AccountRow({ acc, onStart, onSetNiche, liveUpdate }) {
  const meta = STATUS_META[acc.status] || STATUS_META.offline
  const Icon = meta.icon
  const isLive = liveUpdate?.account_id === acc.id
  const displayDay = isLive ? liveUpdate.day : acc.day

  return (
    <tr className={`border-b border-border hover:bg-surface2/40 transition-colors ${isLive ? 'bg-accent/3' : ''}`}>
      <td className="px-4 py-3">
        <div className="flex items-center gap-2.5">
          <div
            className="w-8 h-8 rounded-lg flex items-center justify-center text-xs font-black flex-shrink-0"
            style={{ background: `${meta.color}18`, color: meta.color }}
          >
            {(acc.username || acc.phone || '?')[0].toUpperCase()}
          </div>
          <div>
            <div className="text-sm font-bold">
              {acc.username ? `@${acc.username}` : acc.phone}
            </div>
            {isLive && (
              <div className="text-[10px] font-mono text-accent flex items-center gap-1">
                <span className="w-1.5 h-1.5 rounded-full bg-accent pulse-dot inline-block" />
                Прогрев идёт...
              </div>
            )}
          </div>
        </div>
      </td>

      <td className="px-4 py-3">
        <div className="flex items-center gap-2">
          <Icon size={13} style={{ color: meta.color }} />
          <Badge color={meta.badgeColor}>{meta.label}</Badge>
        </div>
      </td>

      <td className="px-4 py-3">
        <div className="w-32">
          <div className="flex justify-between mb-1.5">
            <span className="text-[10px] font-mono text-muted">
              {DAY_LABELS[Math.min(displayDay, 5)]?.label}
            </span>
            <span className="text-[10px] font-mono text-accent">{displayDay}/5</span>
          </div>
          <WarmupBar day={displayDay} />
        </div>
      </td>

      <td className="px-4 py-3">
        <div className="text-xs font-mono">
          <div className="text-muted">Отправлено</div>
          <div className="text-[#e8eaf0] font-bold">{acc.sent_today}/{acc.daily_limit}</div>
        </div>
      </td>

      <td className="px-4 py-3">
        {acc.is_warmed
          ? <Badge color="green">✓ Прогрет</Badge>
          : <Badge color="purple">Ещё нет</Badge>
        }
      </td>

      <td className="px-4 py-3">
        <div className="flex gap-1.5">
          <button
            className="btn-ghost text-xs px-2.5 py-1.5"
            onClick={() => onStart(acc.id)}
            title="Запустить шаг прогрева"
          >
            <Play size={11} /> Шаг
          </button>
          <button
            className="btn-ghost text-xs px-2.5 py-1.5"
            onClick={() => onSetNiche(acc)}
            title="Настроить нишу"
          >
            <Settings size={11} />
          </button>
        </div>
      </td>
    </tr>
  )
}

export default function WarmupPage() {
  const [stats, setStats]       = useState(null)
  const [loading, setLoading]   = useState(true)
  const [running, setRunning]   = useState(false)
  const [nicheModal, setNicheModal] = useState(null) // account object
  const [nicheChannels, setNicheChannels] = useState({})
  const [liveUpdates, setLiveUpdates] = useState({})  // {account_id: update}

  // WS live events
  useWebSocket({
    onEvent: useCallback((event, data) => {
      if (event === 'warmup_progress') {
        setLiveUpdates(prev => ({ ...prev, [data.account_id]: data }))
        // Обновляем статистику через 2 сек
        setTimeout(() => load(false), 2000)
      }
    }, []),
  })

  const load = async (showLoading = true) => {
    if (showLoading) setLoading(true)
    try {
      const [s, nc] = await Promise.all([
        api.get('/warmup/stats'),
        api.get('/warmup/niche-channels'),
      ])
      setStats(s.data)
      setNicheChannels(nc.data)
    } catch { /* API might not be available in dev */ }
    setLoading(false)
  }

  useEffect(() => { load() }, [])

  const handleStart = async (accountId) => {
    try {
      await api.post(`/warmup/${accountId}/start`)
      toast.success('Шаг прогрева запущен')
    } catch { toast.error('Ошибка запуска') }
  }

  const handleRunCycle = async () => {
    setRunning(true)
    try {
      await api.post('/warmup/run-cycle')
      toast.success('Цикл прогрева запущен для всех аккаунтов')
    } catch { toast.error('Ошибка') }
    setTimeout(() => { setRunning(false); load() }, 3000)
  }

  const handleSetNiche = async (niche) => {
    if (!nicheModal) return
    try {
      await api.post(`/warmup/${nicheModal.id}/niche`, { niche })
      toast.success(`Ниша ${niche} установлена`)
      setNicheModal(null)
    } catch { toast.error('Ошибка') }
  }

  const timeline = stats?.warmup_timeline || []
  const activeCount = stats?.active ?? 0
  const warmingCount = stats?.warming ?? 0
  const bannedCount = stats?.banned ?? 0

  return (
    <Layout>
      <Topbar
        title="Прогрев аккаунтов"
        subtitle={`${activeCount} готовы · ${warmingCount} в прогреве`}
        actions={
          <div className="flex gap-2">
            <button className="btn-ghost" onClick={() => load()}>
              <RefreshCw size={14} /> Обновить
            </button>
            <button
              className="btn-primary"
              onClick={handleRunCycle}
              disabled={running}
            >
              <Flame size={14} className={running ? 'animate-pulse' : ''} />
              {running ? 'Запущено...' : 'Прогреть всех'}
            </button>
          </div>
        }
      />

      <div className="p-8 space-y-6">

        {/* Status cards */}
        <div className="grid grid-cols-5 gap-4">
          {[
            { label: 'Всего',     value: stats?.total ?? '—',   color: '#5a5f72',  icon: Shield   },
            { label: 'Активных',  value: activeCount,            color: '#00ff9d',  icon: CheckCircle2 },
            { label: 'Прогрев',   value: warmingCount,           color: '#ffd32a',  icon: Flame    },
            { label: 'Лимит',     value: stats?.limited ?? 0,    color: '#ff6b35',  icon: AlertTriangle },
            { label: 'Бан',       value: bannedCount,            color: '#ff4757',  icon: WifiOff  },
          ].map(s => (
            <div key={s.label} className="stat-card animate-fade-up">
              <div className="absolute top-0 right-0 w-14 h-14 rounded-bl-full opacity-10"
                   style={{ background: s.color }} />
              <div className="w-7 h-7 rounded-lg flex items-center justify-center mb-2"
                   style={{ background: `${s.color}18` }}>
                <s.icon size={14} style={{ color: s.color }} />
              </div>
              <div className="text-[10px] font-mono text-muted uppercase tracking-widest mb-1">{s.label}</div>
              <div className="text-3xl font-black" style={{ color: s.color }}>{s.value}</div>
            </div>
          ))}
        </div>

        <div className="grid grid-cols-3 gap-5">

          {/* Timeline table */}
          <div className="col-span-2 card overflow-hidden">
            <div className="flex items-center justify-between px-5 py-4 border-b border-border">
              <div className="font-bold text-sm">Аккаунты</div>
              <div className="text-[10px] font-mono text-muted">
                Живые обновления через WebSocket
              </div>
            </div>

            {loading ? (
              <div className="flex justify-center py-12"><Spinner /></div>
            ) : timeline.length === 0 ? (
              <Empty icon={Shield} text="Нет аккаунтов для прогрева" />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full">
                  <thead>
                    <tr className="border-b border-border">
                      {['Аккаунт', 'Статус', 'Прогрев', 'Лимит', 'Готов', ''].map(h => (
                        <th key={h} className="px-4 py-3 text-left text-[10px] font-mono text-muted uppercase tracking-wider">
                          {h}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {timeline.map(acc => (
                      <AccountRow
                        key={acc.id}
                        acc={acc}
                        onStart={handleStart}
                        onSetNiche={setNicheModal}
                        liveUpdate={liveUpdates[acc.id]}
                      />
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* Right: Plan + Niche channels */}
          <div className="space-y-5">

            {/* Day plan */}
            <div className="card p-5">
              <div className="text-sm font-bold mb-4">План прогрева по дням</div>
              <div className="space-y-3">
                {Object.entries(DAY_LABELS).map(([day, info]) => (
                  <div key={day} className="flex gap-3 items-start">
                    <div className={`w-6 h-6 rounded-full flex items-center justify-center text-[10px] font-black flex-shrink-0 ${
                      day === '5' ? 'bg-green/20 text-green' :
                      Number(day) >= 3 ? 'bg-yellow/15 text-yellow' :
                      'bg-accent/10 text-accent'
                    }`}>
                      {day === '5' ? '✓' : day}
                    </div>
                    <div>
                      <div className="text-xs font-bold">{info.label}</div>
                      <div className="text-[11px] text-muted">{info.desc}</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Niche channels */}
            <div className="card p-5">
              <div className="text-sm font-bold mb-4">Авто-подписка по нишам</div>
              <div className="space-y-2">
                {NICHES.map(n => {
                  const channels = nicheChannels[n.id]?.channels || []
                  return (
                    <div key={n.id} className="flex items-center justify-between bg-surface2 rounded-lg px-3 py-2.5">
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-bold" style={{ color: n.color }}>{n.label}</span>
                      </div>
                      <span className="text-[10px] font-mono text-muted">
                        {channels.length} каналов
                      </span>
                    </div>
                  )
                })}
              </div>
              <div className="mt-3 text-[11px] font-mono text-muted">
                Аккаунты подписываются до 5 каналов/день автоматически
              </div>
            </div>

            {/* Anti-ban rules */}
            <div className="card p-5">
              <div className="text-sm font-bold mb-3">Антибан правила</div>
              <div className="space-y-2">
                {[
                  { rule: 'Макс. 5 подписок/день', ok: true },
                  { rule: 'Рандомные задержки 8-25 сек', ok: true },
                  { rule: 'Проверка SpamBot каждые 3 дня', ok: true },
                  { rule: 'Имитация скорости чтения', ok: true },
                  { rule: 'Авто-замена при бане', ok: true },
                  { rule: 'Ротация ниш по аккаунту', ok: true },
                ].map(r => (
                  <div key={r.rule} className="flex items-center gap-2 text-xs">
                    <CheckCircle2 size={12} className={r.ok ? 'text-green' : 'text-muted'} />
                    <span className={r.ok ? 'text-[#e8eaf0]' : 'text-muted'}>{r.rule}</span>
                  </div>
                ))}
              </div>
            </div>

          </div>
        </div>
      </div>

      {/* Set niche modal */}
      <Modal
        open={!!nicheModal}
        onClose={() => setNicheModal(null)}
        title={`Ниша аккаунта ${nicheModal?.username ? '@' + nicheModal.username : nicheModal?.phone}`}
      >
        <p className="text-xs text-muted mb-4">
          Аккаунт будет подписываться на каналы этой ниши во время прогрева.
          Выбирай нишу под офферы которые будешь лить.
        </p>
        <div className="grid grid-cols-2 gap-2">
          {NICHES.map(n => (
            <button
              key={n.id}
              className="flex items-center gap-2.5 px-4 py-3 rounded-xl border border-border
                         bg-surface2 hover:border-accent/30 transition-all text-left"
              onClick={() => handleSetNiche(n.id)}
            >
              <div className="w-2 h-2 rounded-full flex-shrink-0" style={{ background: n.color }} />
              <div>
                <div className="text-sm font-bold">{n.label}</div>
                <div className="text-[10px] font-mono text-muted">
                  {nicheChannels[n.id]?.count ?? '—'} каналов
                </div>
              </div>
            </button>
          ))}
        </div>
      </Modal>
    </Layout>
  )
}
