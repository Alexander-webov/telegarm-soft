// Analytics.jsx
import { useEffect, useState } from 'react'
import { BarChart, Bar, AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell } from 'recharts'
import { Layout, Topbar } from '../components/layout/Layout'
import { StatCard } from '../components/ui'
import { analyticsApi, cpaApi } from '../api/client'
import { TrendingUp, MousePointer, Users, DollarSign } from 'lucide-react'

const COLORS = ['#00e5ff', '#00ff9d', '#ff6b35', '#a78bfa', '#ffd32a']

const TT = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null
  return (
    <div className="bg-surface border border-border rounded-lg px-3 py-2 text-xs font-mono">
      <div className="text-muted mb-1">{label}</div>
      {payload.map(p => <div key={p.name} style={{ color: p.color }}>{p.name}: {p.value}</div>)}
    </div>
  )
}

const WEEKLY = [
  { d: 'Пн', clicks: 120, leads: 8,  revenue: 96  },
  { d: 'Вт', clicks: 230, leads: 15, revenue: 192 },
  { d: 'Ср', clicks: 180, leads: 11, revenue: 143 },
  { d: 'Чт', clicks: 310, leads: 21, revenue: 287 },
  { d: 'Пт', clicks: 270, leads: 18, revenue: 247 },
  { d: 'Сб', clicks: 380, leads: 26, revenue: 342 },
  { d: 'Вс', clicks: 420, leads: 30, revenue: 390 },
]

const PIE_DATA = [
  { name: 'Admitad',   value: 38 },
  { name: 'LeadGid',   value: 27 },
  { name: 'Alfaleads', value: 20 },
  { name: 'Own',       value: 15 },
]

export default function Analytics() {
  const [stats, setStats] = useState(null)
  const [cpa, setCpa] = useState(null)

  useEffect(() => {
    analyticsApi.dashboard().then(setStats).catch(() => {})
    cpaApi.stats().then(setCpa).catch(() => {})
  }, [])

  const rev = cpa?.total?.revenue ?? stats?.revenue ?? 1697
  const leads = cpa?.total?.leads ?? stats?.leads ?? 129
  const clicks = cpa?.total?.clicks ?? stats?.clicks ?? 1910
  const cr = cpa?.total?.cr ?? stats?.cr ?? 6.75

  return (
    <Layout>
      <Topbar title="Аналитика" subtitle="Трекинг · ROI · Конверсии"/>
      <div className="p-8 space-y-6">
        <div className="grid grid-cols-4 gap-4">
          <StatCard label="Кликов" value={clicks.toLocaleString()} delta="+18%" deltaUp icon={MousePointer} accent="#00e5ff"/>
          <StatCard label="Лидов" value={leads} delta="+12%" deltaUp icon={Users} accent="#00ff9d"/>
          <StatCard label="CR" value={`${cr}%`} delta="+0.4%" deltaUp icon={TrendingUp} accent="#ff6b35"/>
          <StatCard label="Доход" value={`$${Math.round(rev)}`} delta="+$247 неделя" deltaUp icon={DollarSign} accent="#a78bfa"/>
        </div>

        <div className="grid grid-cols-3 gap-5">
          <div className="col-span-2 card">
            <div className="px-5 py-4 border-b border-border">
              <div className="font-bold text-sm">Клики и доход по дням</div>
            </div>
            <div className="p-5 h-52">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={WEEKLY}>
                  <XAxis dataKey="d" tick={{ fill: '#5a5f72', fontSize: 11, fontFamily: 'JetBrains Mono' }} axisLine={false} tickLine={false}/>
                  <YAxis hide/>
                  <Tooltip content={<TT/>}/>
                  <Bar dataKey="clicks"  fill="#00e5ff" opacity={0.7} radius={[3,3,0,0]}/>
                  <Bar dataKey="revenue" fill="#00ff9d" opacity={0.7} radius={[3,3,0,0]}/>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="card">
            <div className="px-5 py-4 border-b border-border font-bold text-sm">Лиды по сетям</div>
            <div className="p-5 flex flex-col items-center">
              <PieChart width={140} height={140}>
                <Pie data={PIE_DATA} cx={70} cy={70} innerRadius={45} outerRadius={65} dataKey="value" strokeWidth={0}>
                  {PIE_DATA.map((_, i) => <Cell key={i} fill={COLORS[i]}/>)}
                </Pie>
              </PieChart>
              <div className="w-full mt-3 space-y-1.5">
                {PIE_DATA.map((d, i) => (
                  <div key={d.name} className="flex items-center justify-between text-xs">
                    <div className="flex items-center gap-2">
                      <span className="w-2 h-2 rounded-full flex-shrink-0" style={{ background: COLORS[i] }}/>
                      <span className="font-mono text-muted">{d.name}</span>
                    </div>
                    <span className="font-mono font-bold" style={{ color: COLORS[i] }}>{d.value}%</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    </Layout>
  )
}
