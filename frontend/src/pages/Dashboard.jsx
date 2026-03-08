import { useEffect, useState, useRef, useCallback } from 'react'
import { Radio, Send, Users, BarChart3, TrendingUp, DollarSign, MousePointer, Zap, Bell, X, CheckCircle2, AlertTriangle, Info } from 'lucide-react'
import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer, BarChart, Bar } from 'recharts'
import { Layout, Topbar } from '../components/layout/Layout'
import { StatCard, Sparkline, Badge, ProgressBar } from '../components/ui'
import { analyticsApi, cpaApi } from '../api/client'
import { useRealtimeStore } from '../hooks/useWebSocket'
import axios from 'axios'

const FEED_MOCK = [
  { ch: '@cryptowhales', text: 'Новый сигнал по USDT — огромный объём входит', kw: 'USDT', color: '#00e5ff', t: '14:32' },
  { ch: '@arbsecret',    text: 'Закрытый слив на топовый оффер — только для своих', kw: 'слив', color: '#a78bfa', t: '14:29' },
  { ch: '@dropsmoney',   text: 'Получи депозит 200% бонусом — акция до конца недели', kw: 'депозит', color: '#00ff9d', t: '14:25' },
  { ch: '@bettersclub',  text: 'Экспресс на вечер — крипта против беттинга', kw: 'крипта', color: '#ff6b35', t: '14:21' },
  { ch: '@cryptowhales', text: 'ETH пробил поддержку — ждём откат к 2800', kw: 'крипта', color: '#00e5ff', t: '14:17' },
]

const CHART_DATA = [
  { d: 'Пн', sent: 420, leads: 18 }, { d: 'Вт', sent: 680, leads: 31 },
  { d: 'Ср', sent: 510, leads: 22 }, { d: 'Чт', sent: 890, leads: 44 },
  { d: 'Пт', sent: 730, leads: 38 }, { d: 'Сб', sent: 960, leads: 51 },
  { d: 'Вс', sent: 1284, leads: 63 },
]

const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null
  return (
    <div className="bg-surface border border-border rounded-lg px-3 py-2 text-xs font-mono">
      <div className="text-muted mb-1">{label}</div>
      <div className="text-accent">{payload[0]?.value} отправлено</div>
      <div className="text-green">{payload[1]?.value} лидов</div>
    </div>
  )
}

export default function Dashboard() {
  const [stats, setStats] = useState(null)
  const [cpaStats, setCpaStats] = useState(null)
  const [feed, setFeed] = useState(FEED_MOCK)
  const [warmupStats, setWarmupStats] = useState(null)
  const feedIdx = useRef(0)

  // Live WebSocket
  const { connected, alerts, campaignProgress, warmupUpdates, recentConversions, dismissAlert } = useRealtimeStore()

  useEffect(() => {
    analyticsApi.dashboard().then(setStats).catch(() => {})
    cpaApi.stats().then(setCpaStats).catch(() => {})
    axios.get('/api/warmup/stats').then(r => setWarmupStats(r.data)).catch(() => {})

    // Simulate live feed
    const newItems = [
      { ch: '@arbsecret',   text: 'СРОЧНО: USDT оффер с конверсией 18%!', kw: 'USDT',  color: '#a78bfa', t: '' },
      { ch: '@dropsmoney',  text: 'Казино открыло новый турнир — призовой фонд $50k', kw: 'Казино', color: '#00ff9d', t: '' },
      { ch: '@cryptowhales',text: 'Топ 5 монет для арбитража — список внутри',       kw: 'крипта', color: '#00e5ff', t: '' },
    ]
    const timer = setInterval(() => {
      const now = new Date()
      const t = `${String(now.getHours()).padStart(2,'0')}:${String(now.getMinutes()).padStart(2,'0')}`
      const item = { ...newItems[feedIdx.current % newItems.length], t }
      feedIdx.current++
      setFeed(f => [item, ...f].slice(0, 10))
    }, 5000)
    return () => clearInterval(timer)
  }, [])

  return (
    <Layout>
      <Topbar title="Обзор" subtitle="Dashboard · Real-time"
        actions={
          <div className="flex items-center gap-2">
            <div className={"flex items-center gap-1.5 px-3 py-1.5 rounded-full text-[11px] font-mono font-semibold border " + (connected ? "bg-green/10 border-green/25 text-green" : "bg-red/10 border-red/25 text-red")}>
              <span className={"w-1.5 h-1.5 rounded-full " + (connected ? "bg-green pulse-dot" : "bg-red")} />
              {connected ? 'LIVE' : 'OFFLINE'}
            </div>
          </div>
        }
      />
      {/* WS Alerts */}
      {alerts.length > 0 && (
        <div className="px-8 pt-4 space-y-2">
          {alerts.slice(0,3).map(a => (
            <div key={a.id} className={"flex items-center gap-3 px-4 py-2.5 rounded-xl text-sm border " +
              (a.level === 'error' ? 'bg-red/5 border-red/20 text-red' :
               a.level === 'warning' ? 'bg-yellow/5 border-yellow/20 text-yellow' :
               'bg-green/5 border-green/20 text-green')}>
              <Info size={14}/>
              <span className="flex-1 font-mono text-xs">{a.message}</span>
              <button onClick={() => dismissAlert(a.id)} className="opacity-60 hover:opacity-100"><X size={13}/></button>
            </div>
          ))}
        </div>
      )}
      <div className="p-8 space-y-6">

        {/* Stats row */}
        <div className="grid grid-cols-4 gap-4">
          <StatCard label="Каналов" value={stats?.channels ?? '47'} delta="+3 сегодня" deltaUp icon={Radio} accent="#00e5ff" />
          <StatCard label="Отправлено" value={stats?.total_sent?.toLocaleString() ?? '1 284'} delta="+18% к вчера" deltaUp icon={Send} accent="#00ff9d" />
          <StatCard label="Лиды" value={cpaStats?.total?.leads ?? stats?.leads ?? '63'} delta="+12% неделя" deltaUp icon={Zap} accent="#ff6b35" />
          <StatCard label="Доход" value={`$${(cpaStats?.total?.revenue ?? stats?.revenue ?? 847).toFixed(0)}`} delta="+$124 сегодня" deltaUp icon={DollarSign} accent="#7c3aed" />
        </div>

        <div className="grid grid-cols-3 gap-5">

          {/* Chart */}
          <div className="col-span-2 card">
            <div className="flex items-center justify-between px-5 py-4 border-b border-border">
              <div>
                <div className="font-bold text-sm">Активность за 7 дней</div>
                <div className="text-xs font-mono text-muted mt-0.5">Отправлено / Лиды</div>
              </div>
              <div className="flex gap-4 text-xs font-mono">
                <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-accent inline-block"/>Отправлено</span>
                <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-green inline-block"/>Лиды</span>
              </div>
            </div>
            <div className="p-5 h-52">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={CHART_DATA}>
                  <defs>
                    <linearGradient id="gSent" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#00e5ff" stopOpacity={0.15}/>
                      <stop offset="95%" stopColor="#00e5ff" stopOpacity={0}/>
                    </linearGradient>
                    <linearGradient id="gLeads" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#00ff9d" stopOpacity={0.15}/>
                      <stop offset="95%" stopColor="#00ff9d" stopOpacity={0}/>
                    </linearGradient>
                  </defs>
                  <XAxis dataKey="d" tick={{ fill: '#5a5f72', fontSize: 11, fontFamily: 'JetBrains Mono' }} axisLine={false} tickLine={false}/>
                  <YAxis hide />
                  <Tooltip content={<CustomTooltip />} />
                  <Area type="monotone" dataKey="sent"  stroke="#00e5ff" strokeWidth={2} fill="url(#gSent)"  dot={false}/>
                  <Area type="monotone" dataKey="leads" stroke="#00ff9d" strokeWidth={2} fill="url(#gLeads)" dot={false}/>
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* CPA stats */}
          <div className="card">
            <div className="px-5 py-4 border-b border-border">
              <div className="font-bold text-sm">CPA Сети</div>
              <div className="text-xs font-mono text-muted mt-0.5">Суммарно за 7 дней</div>
            </div>
            <div className="p-5 space-y-4">
              {[
                { n: 'Admitad',    c: '#00e5ff', leads: cpaStats?.by_network?.admitad?.leads ?? 24,    rev: cpaStats?.by_network?.admitad?.revenue ?? 312 },
                { n: 'LeadGid',    c: '#00ff9d', leads: cpaStats?.by_network?.leadgid?.leads ?? 18,    rev: cpaStats?.by_network?.leadgid?.revenue ?? 198 },
                { n: 'Alfaleads',  c: '#ff6b35', leads: cpaStats?.by_network?.alfaleads?.leads ?? 12,  rev: cpaStats?.by_network?.alfaleads?.revenue ?? 144 },
                { n: 'Own',        c: '#a78bfa', leads: 9,   rev: 193 },
              ].map(net => (
                <div key={net.n}>
                  <div className="flex justify-between text-xs mb-1.5">
                    <span className="font-semibold" style={{ color: net.c }}>{net.n}</span>
                    <span className="font-mono text-muted">{net.leads} лидов · <span className="text-green">${net.rev}</span></span>
                  </div>
                  <div className="h-1 bg-border rounded-full overflow-hidden">
                    <div className="h-full rounded-full" style={{ width: `${Math.min(100, (net.leads / 63) * 100)}%`, background: net.c }} />
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Live feed + top channels */}
        <div className="grid grid-cols-3 gap-5">
          <div className="col-span-2 card">
            <div className="flex items-center justify-between px-5 py-4 border-b border-border">
              <div className="font-bold text-sm">Живая лента</div>
              <div className="flex items-center gap-1.5 text-[11px] font-mono text-green">
                <span className="w-1.5 h-1.5 rounded-full bg-green pulse-dot" /> AUTO
              </div>
            </div>
            <div className="divide-y divide-border max-h-72 overflow-y-auto">
              {feed.map((item, i) => (
                <div key={i} className="flex gap-3 px-5 py-3 hover:bg-surface2/50 transition-colors">
                  <div className="w-2 h-2 rounded-full mt-1.5 flex-shrink-0"
                       style={{ background: item.color, boxShadow: `0 0 6px ${item.color}60` }} />
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between mb-0.5">
                      <span className="text-xs font-bold" style={{ color: item.color }}>{item.ch}</span>
                      <span className="text-[10px] font-mono text-muted">{item.t}</span>
                    </div>
                    <p className="text-xs text-muted leading-snug truncate">
                      {item.text.split(item.kw).map((part, j, arr) => (
                        <span key={j}>{part}{j < arr.length - 1 &&
                          <span className="text-accent2 font-bold">{item.kw}</span>}
                        </span>
                      ))}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Keywords */}
          <div className="card">
            <div className="px-5 py-4 border-b border-border font-bold text-sm">Ключевые слова</div>
            <div className="p-4 space-y-2">
              {[
                { kw: 'USDT',    n: 248, color: '#00e5ff' },
                { kw: 'крипта',  n: 183, color: '#a78bfa' },
                { kw: 'слив',    n: 97,  color: '#ff4757' },
                { kw: 'депозит', n: 74,  color: '#00ff9d' },
                { kw: 'казино',  n: 52,  color: '#ff6b35' },
                { kw: 'BTС',     n: 41,  color: '#ffd32a' },
              ].map(kw => (
                <div key={kw.kw} className="flex items-center justify-between bg-surface2 rounded-lg px-3 py-2">
                  <span className="text-xs font-mono font-bold" style={{ color: kw.color }}>{kw.kw}</span>
                  <span className="text-[11px] font-mono text-muted">{kw.n}</span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Warmup stats */}
        {warmupStats && (
          <div className="card">
            <div className="flex items-center justify-between px-5 py-4 border-b border-border">
              <div className="font-bold text-sm">Прогрев аккаунтов</div>
              <div className="flex gap-3 text-xs font-mono">
                <span className="text-green">{warmupStats.active} активных</span>
                <span className="text-yellow">{warmupStats.warming} в прогреве</span>
              </div>
            </div>
            <div className="grid grid-cols-4 divide-x divide-border">
              {(warmupStats.warmup_timeline || []).slice(0, 8).map(acc => {
                const dayPct = Math.min(100, (acc.day / 5) * 100)
                const statusColor = acc.is_warmed ? '#00ff9d' : acc.day >= 3 ? '#ffd32a' : '#00e5ff'
                return (
                  <div key={acc.id} className="p-4">
                    <div className="text-xs font-bold truncate mb-0.5">{acc.username ? '@' + acc.username : acc.phone}</div>
                    <div className="text-[10px] font-mono text-muted mb-2">День {acc.day}/5</div>
                    <ProgressBar value={acc.day} max={5} color={statusColor}/>
                    <div className="flex justify-between mt-1.5">
                      <span className="text-[10px] font-mono" style={{color: statusColor}}>
                        {acc.is_warmed ? '✓ Готов' : 'Прогрев'}
                      </span>
                      <span className="text-[10px] font-mono text-muted">{acc.sent_today}/{acc.daily_limit}</span>
                    </div>
                  </div>
                )
              })}
            </div>
          </div>
        )}

        {/* Recent WS conversions */}
        {recentConversions.length > 0 && (
          <div className="card">
            <div className="px-5 py-4 border-b border-border font-bold text-sm">Конверсии в реальном времени</div>
            <div className="divide-y divide-border">
              {recentConversions.slice(0, 5).map((c, i) => (
                <div key={i} className="flex items-center justify-between px-5 py-3">
                  <div className="flex items-center gap-3">
                    <span className="w-2 h-2 rounded-full bg-green pulse-dot"/>
                    <span className="text-xs font-mono text-muted">{c.slug}</span>
                    <Badge color="green">{c.event_type}</Badge>
                  </div>
                  <span className="text-sm font-black text-green">{c.payout ? '$' + c.payout : '—'}</span>
                </div>
              ))}
            </div>
          </div>
        )}

      </div>
    </Layout>
  )
}
