import { useEffect, useState } from 'react'
import { Plus, RefreshCw, Link2, ExternalLink, Zap, DollarSign } from 'lucide-react'
import toast from 'react-hot-toast'
import { Layout, Topbar } from '../components/layout/Layout'
import { Modal, FormField, Badge, Spinner, Empty } from '../components/ui'
import { offersApi, cpaApi } from '../api/client'

const NETWORK_STYLE = {
  own:       { label: 'Own',       color: '#a78bfa', bg: 'bg-accent3/10' },
  admitad:   { label: 'Admitad',   color: '#00e5ff', bg: 'bg-accent/10'  },
  leadgid:   { label: 'LeadGid',   color: '#00ff9d', bg: 'bg-green/10'   },
  alfaleads: { label: 'Alfaleads', color: '#ff6b35', bg: 'bg-accent2/10' },
}

const PAYOUT_COLOR = { CPA: 'green', CPL: 'blue', CPI: 'yellow', RevShare: 'purple' }

function OfferCard({ offer, onCreateLink }) {
  const net = NETWORK_STYLE[offer.network] || NETWORK_STYLE.own
  return (
    <div className="card p-4 hover:border-accent/20 transition-colors flex flex-col gap-3">
      <div className="flex items-start justify-between">
        <div className="flex-1 min-w-0">
          <div className="font-bold text-sm mb-1 truncate">{offer.name}</div>
          <div className="text-xs text-muted line-clamp-2">{offer.description || '—'}</div>
        </div>
        <div className={`ml-3 px-2 py-0.5 rounded text-[10px] font-mono font-bold ${net.bg}`} style={{ color: net.color }}>
          {net.label}
        </div>
      </div>

      <div className="flex items-center gap-2 flex-wrap">
        {offer.category && <Badge color="purple">{offer.category}</Badge>}
        <Badge color={PAYOUT_COLOR[offer.payout_type] || 'blue'}>{offer.payout_type}</Badge>
        {offer.geo?.map(g => <Badge key={g} color="yellow">{g}</Badge>)}
      </div>

      <div className="flex items-center justify-between mt-auto pt-2 border-t border-border">
        <div className="text-lg font-black text-green">
          ${offer.payout ?? '—'}
          <span className="text-xs font-mono text-muted ml-1">{offer.currency}</span>
        </div>
        <div className="flex gap-2">
          <a href={offer.destination_url} target="_blank" rel="noopener noreferrer"
             className="btn-ghost text-xs px-2.5 py-1.5">
            <ExternalLink size={12}/>
          </a>
          <button className="btn-primary text-xs px-3 py-1.5" onClick={() => onCreateLink(offer)}>
            <Link2 size={12}/> UTM-ссылка
          </button>
        </div>
      </div>
    </div>
  )
}

export default function Offers() {
  const [offers, setOffers]     = useState([])
  const [networks, setNetworks] = useState([])
  const [loading, setLoading]   = useState(true)
  const [syncing, setSyncing]   = useState(false)
  const [addOpen, setAddOpen]   = useState(false)
  const [linkModal, setLinkModal] = useState(null)
  const [filter, setFilter]     = useState('all')

  const [form, setForm] = useState({
    name: '', destination_url: '', payout: '', payout_type: 'CPA',
    currency: 'USD', category: '', description: '',
  })

  const load = async () => {
    setLoading(true)
    const [o, n] = await Promise.all([offersApi.list().catch(() => []), cpaApi.networks().catch(() => [])])
    setOffers(o); setNetworks(n); setLoading(false)
  }

  useEffect(() => { load() }, [])

  const handleSync = async () => {
    setSyncing(true)
    toast.loading('Синхронизируем офферы...', { id: 'sync' })
    await cpaApi.sync().catch(() => {})
    setTimeout(() => { load(); setSyncing(false); toast.success('Офферы обновлены!', { id: 'sync' }) }, 2000)
  }

  const handleCreate = async () => {
    try {
      await offersApi.create({ ...form, payout: form.payout ? +form.payout : null })
      toast.success('Оффер добавлен')
      setAddOpen(false)
      load()
    } catch { toast.error('Ошибка') }
  }

  const handleCreateLink = async (offer) => {
    try {
      const res = await offersApi.createLink(offer.id)
      setLinkModal({ url: res.short_url, offer: offer.name })
    } catch { toast.error('Ошибка создания ссылки') }
  }

  const filtered = filter === 'all' ? offers : offers.filter(o => o.network === filter)

  return (
    <Layout>
      <Topbar
        title="Офферы"
        subtitle={`${offers.length} офферов · ${networks.filter(n => n.connected).length} сетей подключено`}
        actions={
          <div className="flex gap-2">
            <button className="btn-ghost" onClick={handleSync} disabled={syncing}>
              <RefreshCw size={14} className={syncing ? 'animate-spin' : ''}/> Синхронизировать
            </button>
            <button className="btn-primary" onClick={() => setAddOpen(true)}>
              <Plus size={14}/> Свой оффер
            </button>
          </div>
        }
      />

      <div className="p-8">
        {/* Network status */}
        <div className="grid grid-cols-4 gap-4 mb-6">
          {networks.map(n => (
            <div key={n.id} className={`card p-4 ${n.connected ? 'border-green/20' : ''}`}>
              <div className="flex items-center gap-2 mb-1">
                <span className="text-lg">{n.icon}</span>
                <span className="font-bold text-sm">{n.name}</span>
              </div>
              <Badge color={n.connected ? 'green' : 'purple'}>
                {n.connected ? 'Подключено' : 'Настроить'}
              </Badge>
              {!n.connected && n.setup_url && (
                <a href={n.setup_url} target="_blank" rel="noopener noreferrer"
                   className="text-[10px] font-mono text-accent mt-2 block hover:underline">
                  Получить API ключ →
                </a>
              )}
            </div>
          ))}
        </div>

        {/* Filter tabs */}
        <div className="flex gap-2 mb-5">
          {['all', 'own', 'admitad', 'leadgid', 'alfaleads'].map(f => (
            <button key={f}
              onClick={() => setFilter(f)}
              className={`px-3 py-1.5 rounded-lg text-xs font-mono font-semibold transition-all
                          ${filter === f
                            ? 'bg-accent/10 border border-accent/30 text-accent'
                            : 'bg-surface2 border border-border text-muted hover:text-[#e8eaf0]'}`}>
              {f === 'all' ? 'Все' : f}
              <span className="ml-1.5 text-[10px] opacity-60">
                {f === 'all' ? offers.length : offers.filter(o => o.network === f).length}
              </span>
            </button>
          ))}
        </div>

        {loading ? (
          <div className="flex justify-center py-16"><Spinner/></div>
        ) : filtered.length === 0 ? (
          <div className="card">
            <Empty icon={Zap} text="Нет офферов. Нажми «Синхронизировать» или добавь свой."
              action={<button className="btn-ghost" onClick={handleSync}><RefreshCw size={14}/> Синхронизировать</button>}/>
          </div>
        ) : (
          <div className="grid grid-cols-3 gap-4">
            {filtered.map(o => <OfferCard key={o.id} offer={o} onCreateLink={handleCreateLink}/>)}
          </div>
        )}
      </div>

      {/* Add own offer */}
      <Modal open={addOpen} onClose={() => setAddOpen(false)} title="Добавить свой оффер" wide>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <FormField label="Название">
              <input className="input" placeholder="Название оффера" value={form.name}
                     onChange={e => setForm({...form, name: e.target.value})}/>
            </FormField>
            <FormField label="Ссылка (destination URL)">
              <input className="input" placeholder="https://your-offer.com/..." value={form.destination_url}
                     onChange={e => setForm({...form, destination_url: e.target.value})}/>
            </FormField>
            <FormField label="Описание">
              <textarea className="input resize-none h-20" value={form.description}
                        onChange={e => setForm({...form, description: e.target.value})}/>
            </FormField>
          </div>
          <div>
            <div className="grid grid-cols-2 gap-3">
              <FormField label="Выплата">
                <input className="input" type="number" placeholder="0.00" value={form.payout}
                       onChange={e => setForm({...form, payout: e.target.value})}/>
              </FormField>
              <FormField label="Тип">
                <select className="input" value={form.payout_type}
                        onChange={e => setForm({...form, payout_type: e.target.value})}>
                  <option>CPA</option><option>CPL</option><option>CPI</option><option>RevShare</option>
                </select>
              </FormField>
            </div>
            <FormField label="Категория">
              <select className="input" value={form.category}
                      onChange={e => setForm({...form, category: e.target.value})}>
                <option value="">— выбрать —</option>
                <option>Crypto</option><option>Gambling</option><option>Finance</option>
                <option>Nutra</option><option>Adult</option><option>Other</option>
              </select>
            </FormField>
            <FormField label="Валюта">
              <select className="input" value={form.currency}
                      onChange={e => setForm({...form, currency: e.target.value})}>
                <option>USD</option><option>EUR</option><option>RUB</option>
              </select>
            </FormField>
          </div>
        </div>
        <button className="btn-primary w-full justify-center mt-2" onClick={handleCreate}>
          <Zap size={14}/> Добавить оффер
        </button>
      </Modal>

      {/* Link created modal */}
      <Modal open={!!linkModal} onClose={() => setLinkModal(null)} title="UTM-ссылка создана">
        <div className="text-xs text-muted mb-3">Оффер: <strong className="text-[#e8eaf0]">{linkModal?.offer}</strong></div>
        <div className="bg-surface2 border border-accent/20 rounded-lg p-3 font-mono text-sm text-accent break-all mb-4">
          {linkModal?.url}
        </div>
        <div className="flex gap-2">
          <button className="btn-primary flex-1 justify-center"
                  onClick={() => { navigator.clipboard.writeText(linkModal?.url); toast.success('Скопировано!') }}>
            Скопировать
          </button>
          <button className="btn-ghost" onClick={() => setLinkModal(null)}>Закрыть</button>
        </div>
      </Modal>
    </Layout>
  )
}
