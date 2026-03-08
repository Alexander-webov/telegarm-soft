// Discover.jsx
import { useState } from 'react'
import { Search, Globe, Zap, Plus, TrendingUp, Users, BarChart2 } from 'lucide-react'
import toast from 'react-hot-toast'
import { Layout, Topbar } from '../components/layout/Layout'
import { Badge, Spinner, Empty, FormField } from '../components/ui'
import { channelsApi, accountsApi } from '../api/client'
import { useEffect } from 'react'

const CATEGORIES = [
  { id: 'crypto',    label: '₿ Крипта',     color: '#00e5ff' },
  { id: 'gambling',  label: '🎰 Гемблинг',   color: '#ff6b35' },
  { id: 'arbitrage', label: '📊 Арбитраж',   color: '#00ff9d' },
  { id: 'finance',   label: '💰 Финансы',    color: '#ffd32a' },
  { id: 'nutra',     label: '💊 Нутра',      color: '#a78bfa' },
]

function ChannelResult({ ch, onAdd }) {
  return (
    <div className="card p-4 hover:border-accent/20 transition-colors">
      <div className="flex items-start gap-3">
        <div className="w-9 h-9 rounded-xl flex items-center justify-center text-sm font-black flex-shrink-0"
             style={{ background: 'rgba(0,229,255,0.1)', color: '#00e5ff' }}>
          {(ch.title || ch.username || '?')[0].toUpperCase()}
        </div>
        <div className="flex-1 min-w-0">
          <div className="font-bold text-sm truncate">{ch.title || ch.username}</div>
          <div className="text-xs font-mono text-muted">@{ch.username}</div>
        </div>
        <button className="btn-primary text-xs px-2.5 py-1.5 flex-shrink-0" onClick={() => onAdd(ch)}>
          <Plus size={11}/>
        </button>
      </div>
      <div className="grid grid-cols-3 gap-2 mt-3">
        <div className="bg-surface2 rounded-lg p-2 text-center">
          <div className="text-xs font-mono font-bold text-[#e8eaf0]">
            {ch.subscribers ? `${(ch.subscribers/1000).toFixed(0)}K` : '—'}
          </div>
          <div className="text-[10px] font-mono text-muted">подписчики</div>
        </div>
        <div className="bg-surface2 rounded-lg p-2 text-center">
          <div className="text-xs font-mono font-bold text-green">
            {ch.er_percent != null ? `${ch.er_percent}%` : '—'}
          </div>
          <div className="text-[10px] font-mono text-muted">ER</div>
        </div>
        <div className="bg-surface2 rounded-lg p-2 text-center">
          <div className="text-xs font-mono font-bold text-accent">
            {ch.posts_per_day != null ? ch.posts_per_day : '—'}
          </div>
          <div className="text-[10px] font-mono text-muted">постов/д</div>
        </div>
      </div>
      {ch.category && <Badge color="purple" className="mt-2">{ch.category}</Badge>}
    </div>
  )
}

export default function Discover() {
  const [query, setQuery]       = useState('')
  const [results, setResults]   = useState([])
  const [loading, setLoading]   = useState(false)
  const [accounts, setAccounts] = useState([])
  const [accountId, setAccountId] = useState('')
  const [mode, setMode]         = useState('search') // search | category

  useEffect(() => {
    accountsApi.list().then(a => { setAccounts(a); if (a[0]) setAccountId(a[0].id) }).catch(() => {})
  }, [])

  const handleSearch = async () => {
    if (!query.trim()) return
    if (!accountId) { toast.error('Выбери аккаунт для поиска'); return }
    setLoading(true)
    try {
      const r = await channelsApi.search(query, accountId)
      setResults(r.channels || [])
      if (!r.channels?.length) toast('Ничего не найдено')
    } catch { toast.error('Ошибка поиска') }
    setLoading(false)
  }

  const handleCategory = async (cat) => {
    if (!accountId) { toast.error('Выбери аккаунт'); return }
    setLoading(true)
    try {
      const r = await channelsApi.byCategory(cat, accountId)
      setResults(r.channels || [])
      toast.success(`Найдено ${r.found} каналов`)
    } catch { toast.error('Ошибка') }
    setLoading(false)
  }

  const handleAdd = async (ch) => {
    try {
      await channelsApi.bulkAdd([ch.username], accountId)
      toast.success(`@${ch.username} добавлен!`)
    } catch { toast.error('Ошибка добавления') }
  }

  return (
    <Layout>
      <Topbar title="Поиск каналов" subtitle="Разведка · Парсинг ниш"/>
      <div className="p-8">
        <div className="grid grid-cols-3 gap-6">
          <div className="col-span-1">
            {/* Account selector */}
            <div className="card p-4 mb-4">
              <FormField label="Аккаунт для поиска">
                <select className="input" value={accountId} onChange={e => setAccountId(+e.target.value)}>
                  <option value="">— выбрать —</option>
                  {accounts.map(a => (
                    <option key={a.id} value={a.id}>
                      {a.username ? `@${a.username}` : a.phone}
                    </option>
                  ))}
                </select>
              </FormField>
            </div>

            {/* Search by query */}
            <div className="card p-4 mb-4">
              <div className="text-xs font-mono text-muted uppercase tracking-widest mb-3">Поиск по запросу</div>
              <div className="flex gap-2">
                <input className="input flex-1" placeholder="крипта, ставки, btc..."
                       value={query} onChange={e => setQuery(e.target.value)}
                       onKeyDown={e => e.key === 'Enter' && handleSearch()}/>
                <button className="btn-primary px-3" onClick={handleSearch}>
                  <Search size={14}/>
                </button>
              </div>
            </div>

            {/* Search by category */}
            <div className="card p-4">
              <div className="text-xs font-mono text-muted uppercase tracking-widest mb-3">По нише</div>
              <div className="space-y-2">
                {CATEGORIES.map(cat => (
                  <button key={cat.id}
                    onClick={() => handleCategory(cat.id)}
                    className="w-full flex items-center justify-between px-3 py-2.5 rounded-lg
                               bg-surface2 border border-border hover:border-accent/30 transition-all text-sm font-semibold">
                    <span>{cat.label}</span>
                    <span className="text-xs font-mono" style={{ color: cat.color }}>→</span>
                  </button>
                ))}
              </div>
            </div>
          </div>

          {/* Results */}
          <div className="col-span-2">
            <div className="text-xs font-mono text-muted uppercase tracking-widest mb-3">
              {loading ? 'Поиск...' : results.length > 0 ? `Найдено ${results.length} каналов` : 'Результаты'}
            </div>
            {loading ? (
              <div className="flex justify-center py-20"><Spinner/></div>
            ) : results.length === 0 ? (
              <div className="card">
                <Empty icon={Globe} text="Введи запрос или выбери нишу для поиска каналов"/>
              </div>
            ) : (
              <div className="grid grid-cols-2 gap-3">
                {results.map((ch, i) => <ChannelResult key={i} ch={ch} onAdd={handleAdd}/>)}
              </div>
            )}
          </div>
        </div>
      </div>
    </Layout>
  )
}
