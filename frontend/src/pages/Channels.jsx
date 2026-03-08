// Channels.jsx
import { useEffect, useState } from 'react'
import { Plus, Search, Trash2, Play, Download, Radio } from 'lucide-react'
import toast from 'react-hot-toast'
import { Layout, Topbar } from '../components/layout/Layout'
import { Modal, FormField, Badge, Toggle, Spinner, Empty } from '../components/ui'
import { channelsApi, accountsApi } from '../api/client'

export default function Channels() {
  const [channels, setChannels] = useState([])
  const [accounts, setAccounts] = useState([])
  const [loading, setLoading]   = useState(true)
  const [open, setOpen]         = useState(false)
  const [search, setSearch]     = useState('')
  const [form, setForm]         = useState({ username: '', category: '', is_monitored: true, is_parsing: false })

  const load = async () => {
    setLoading(true)
    const [ch, ac] = await Promise.all([channelsApi.list().catch(() => []), accountsApi.list().catch(() => [])])
    setChannels(ch); setAccounts(ac); setLoading(false)
  }

  useEffect(() => { load() }, [])

  const handleAdd = async () => {
    try {
      await channelsApi.create(form)
      toast.success('Канал добавлен')
      setOpen(false); load()
    } catch { toast.error('Ошибка') }
  }

  const handleParse = async (id) => {
    const acc = accounts.find(a => a.status === 'active')
    if (!acc) { toast.error('Нет активных аккаунтов'); return }
    await channelsApi.parseMembers(id, acc.id)
    toast.success('Парсинг участников запущен')
  }

  const filtered = channels.filter(c =>
    !search || c.username.includes(search) || (c.title || '').toLowerCase().includes(search.toLowerCase())
  )

  const CAT_COLOR = { crypto: 'blue', gambling: 'red', arbitrage: 'green', finance: 'yellow', other: 'purple' }

  return (
    <Layout>
      <Topbar
        title="Каналы"
        subtitle={`${channels.length} каналов · ${channels.filter(c => c.is_monitored).length} мониторинг`}
        actions={<button className="btn-primary" onClick={() => setOpen(true)}><Plus size={14}/> Добавить</button>}
      />
      <div className="p-8">
        <div className="flex gap-3 mb-5">
          <div className="relative flex-1 max-w-sm">
            <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted"/>
            <input className="input pl-9" placeholder="Поиск канала..." value={search} onChange={e => setSearch(e.target.value)}/>
          </div>
        </div>

        {loading ? (
          <div className="flex justify-center py-16"><Spinner/></div>
        ) : filtered.length === 0 ? (
          <div className="card">
            <Empty icon={Radio} text="Нет каналов"
              action={<button className="btn-primary" onClick={() => setOpen(true)}><Plus size={14}/> Добавить</button>}/>
          </div>
        ) : (
          <div className="card overflow-hidden">
            <table className="w-full">
              <thead>
                <tr className="border-b border-border">
                  {['Канал','Категория','Подписчики','ER','Постов/д','Мониторинг','Парсинг',''].map(h => (
                    <th key={h} className="px-4 py-3 text-left text-[10px] font-mono text-muted uppercase tracking-wider">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {filtered.map(ch => (
                  <tr key={ch.id} className="hover:bg-surface2/50 transition-colors">
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <div className="w-7 h-7 rounded-lg flex items-center justify-center text-xs font-black bg-accent/10 text-accent">
                          {(ch.username || '?')[0].toUpperCase()}
                        </div>
                        <div>
                          <div className="text-sm font-semibold">@{ch.username}</div>
                          {ch.title && <div className="text-[10px] font-mono text-muted">{ch.title}</div>}
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      {ch.category ? <Badge color={CAT_COLOR[ch.category] || 'purple'}>{ch.category}</Badge> : '—'}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs">
                      {ch.subscribers ? `${(ch.subscribers/1000).toFixed(0)}K` : '—'}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-green">
                      {ch.er_percent != null ? `${ch.er_percent}%` : '—'}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-accent">
                      {ch.posts_per_day ?? '—'}
                    </td>
                    <td className="px-4 py-3"><Toggle checked={ch.is_monitored} onChange={() => {}}/></td>
                    <td className="px-4 py-3"><Toggle checked={ch.is_parsing} onChange={() => {}}/></td>
                    <td className="px-4 py-3">
                      <div className="flex gap-1">
                        <button className="btn-ghost text-xs px-2 py-1" onClick={() => handleParse(ch.id)} title="Парсить участников">
                          <Download size={12}/>
                        </button>
                        <button className="btn-ghost text-xs px-2 py-1 hover:border-red hover:text-red"
                                onClick={async () => { await channelsApi.delete(ch.id); load() }}>
                          <Trash2 size={12}/>
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="Добавить канал">
        <FormField label="Username канала">
          <input className="input" placeholder="@cryptowhales или cryptowhales"
                 value={form.username} onChange={e => setForm({...form, username: e.target.value})}/>
        </FormField>
        <FormField label="Категория">
          <select className="input" value={form.category} onChange={e => setForm({...form, category: e.target.value})}>
            <option value="">— выбрать —</option>
            <option value="crypto">Крипта</option>
            <option value="gambling">Гемблинг</option>
            <option value="arbitrage">Арбитраж</option>
            <option value="finance">Финансы</option>
            <option value="other">Прочее</option>
          </select>
        </FormField>
        <div className="flex gap-6 mb-4">
          <div className="flex items-center gap-2">
            <Toggle checked={form.is_monitored} onChange={v => setForm({...form, is_monitored: v})}/>
            <span className="text-xs text-muted">Мониторинг</span>
          </div>
          <div className="flex items-center gap-2">
            <Toggle checked={form.is_parsing} onChange={v => setForm({...form, is_parsing: v})}/>
            <span className="text-xs text-muted">Парсинг</span>
          </div>
        </div>
        <button className="btn-primary w-full justify-center" onClick={handleAdd}>
          <Plus size={14}/> Добавить канал
        </button>
      </Modal>
    </Layout>
  )
}
