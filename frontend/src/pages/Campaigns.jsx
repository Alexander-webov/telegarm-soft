import { useEffect, useState } from 'react'
import { Plus, Play, Pause, Trash2, Send, Clock, CheckCircle2, AlertCircle } from 'lucide-react'
import toast from 'react-hot-toast'
import { Layout, Topbar } from '../components/layout/Layout'
import { Modal, FormField, Badge, ProgressBar, Spinner, Empty } from '../components/ui'
import { campaignsApi, channelsApi, accountsApi, offersApi } from '../api/client'

const STATUS = {
  draft:     { label: 'Черновик',  color: 'purple' },
  scheduled: { label: 'Запланир.', color: 'yellow' },
  running:   { label: 'Идёт',      color: 'blue'   },
  paused:    { label: 'Пауза',     color: 'yellow' },
  done:      { label: 'Готово',    color: 'green'  },
  failed:    { label: 'Ошибка',    color: 'red'    },
}

const TYPE = {
  dm:      '💬 Личка',
  comment: '💭 Коммент',
  invite:  '👥 Инвайт',
  post:    '📢 Постинг',
}

export default function Campaigns() {
  const [campaigns, setCampaigns] = useState([])
  const [loading, setLoading]     = useState(true)
  const [open, setOpen]           = useState(false)
  const [channels, setChannels]   = useState([])
  const [accounts, setAccounts]   = useState([])

  const [form, setForm] = useState({
    name: '', campaign_type: 'dm', message_text: '',
    target_channels: [], sender_account_ids: [],
    max_recipients: '', delay_between: 30,
    offer_url: '',
  })

  const load = async () => {
    setLoading(true)
    const [c, ch, ac] = await Promise.all([
      campaignsApi.list().catch(() => []),
      channelsApi.list().catch(() => []),
      accountsApi.list().catch(() => []),
    ])
    setCampaigns(c); setChannels(ch); setAccounts(ac); setLoading(false)
  }

  useEffect(() => { load() }, [])

  const handleCreate = async () => {
    try {
      const payload = {
        ...form,
        max_recipients: form.max_recipients ? +form.max_recipients : null,
        delay_between: +form.delay_between,
      }
      await campaignsApi.create(payload)
      toast.success('Кампания создана')
      setOpen(false)
      load()
    } catch { toast.error('Ошибка создания') }
  }

  const handleStart = async (id) => {
    await campaignsApi.start(id)
    toast.success('Рассылка запущена!')
    load()
  }

  const handlePause = async (id) => {
    await campaignsApi.pause(id)
    toast('Поставлена на паузу')
    load()
  }

  const handleDelete = async (id) => {
    await campaignsApi.delete(id)
    toast.success('Удалено')
    load()
  }

  const toggleChannel = (username) => {
    setForm(f => ({
      ...f,
      target_channels: f.target_channels.includes(username)
        ? f.target_channels.filter(c => c !== username)
        : [...f.target_channels, username]
    }))
  }

  const total = campaigns.reduce((a, c) => a + (c.sent_count || 0), 0)
  const running = campaigns.filter(c => c.status === 'running').length

  return (
    <Layout>
      <Topbar
        title="Рассылки"
        subtitle={`${running} активных · ${total.toLocaleString()} отправлено`}
        actions={
          <button className="btn-primary" onClick={() => setOpen(true)}>
            <Plus size={14}/> Новая рассылка
          </button>
        }
      />

      <div className="p-8">
        {loading ? (
          <div className="flex justify-center py-16"><Spinner/></div>
        ) : campaigns.length === 0 ? (
          <div className="card">
            <Empty icon={Send} text="Рассылок ещё нет"
              action={<button className="btn-primary" onClick={() => setOpen(true)}><Plus size={14}/> Создать</button>}/>
          </div>
        ) : (
          <div className="space-y-3">
            {campaigns.map(camp => {
              const st = STATUS[camp.status] || STATUS.draft
              const delivRate = camp.sent_count > 0
                ? Math.round(camp.delivered_count / camp.sent_count * 100) : 0

              return (
                <div key={camp.id} className="card p-5 hover:border-accent/20 transition-colors">
                  <div className="flex items-start gap-4">
                    <div className="flex-1">
                      <div className="flex items-center gap-3 mb-2">
                        <span className="font-bold">{camp.name}</span>
                        <Badge color={st.color}>{st.label}</Badge>
                        <span className="text-xs font-mono text-muted">{TYPE[camp.campaign_type]}</span>
                      </div>

                      <p className="text-xs text-muted mb-3 line-clamp-1">{camp.message_text}</p>

                      {camp.sent_count > 0 && (
                        <div className="flex items-center gap-4 text-xs font-mono">
                          <span className="text-muted">Отправлено: <span className="text-[#e8eaf0]">{camp.sent_count}</span></span>
                          <span className="text-muted">Доставлено: <span className="text-green">{camp.delivered_count}</span></span>
                          <span className="text-muted">Ошибок: <span className="text-red">{camp.failed_count}</span></span>
                          <span className="text-muted">CR: <span className="text-accent">{delivRate}%</span></span>
                        </div>
                      )}

                      {camp.status === 'running' && (
                        <ProgressBar
                          value={camp.delivered_count}
                          max={camp.max_recipients || camp.sent_count || 100}
                          color="#00e5ff"
                          className="mt-3"
                        />
                      )}
                    </div>

                    <div className="flex gap-2 flex-shrink-0">
                      {camp.status === 'draft' || camp.status === 'paused' ? (
                        <button className="btn-primary text-xs px-3 py-1.5" onClick={() => handleStart(camp.id)}>
                          <Play size={12}/> Запустить
                        </button>
                      ) : camp.status === 'running' ? (
                        <button className="btn-ghost text-xs px-3 py-1.5" onClick={() => handlePause(camp.id)}>
                          <Pause size={12}/> Пауза
                        </button>
                      ) : null}
                      <button className="btn-ghost text-xs px-3 py-1.5 hover:border-red hover:text-red"
                              onClick={() => handleDelete(camp.id)}>
                        <Trash2 size={12}/>
                      </button>
                    </div>
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>

      {/* Create Modal */}
      <Modal open={open} onClose={() => setOpen(false)} title="Новая рассылка" wide>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <FormField label="Название">
              <input className="input" placeholder="Крипта оффер #32" value={form.name}
                     onChange={e => setForm({...form, name: e.target.value})}/>
            </FormField>
            <FormField label="Тип рассылки">
              <select className="input" value={form.campaign_type}
                      onChange={e => setForm({...form, campaign_type: e.target.value})}>
                <option value="dm">💬 Личные сообщения</option>
                <option value="comment">💭 Комментарии</option>
                <option value="invite">👥 Инвайтинг</option>
                <option value="post">📢 Постинг в чаты</option>
              </select>
            </FormField>
            <FormField label="Текст сообщения">
              <textarea className="input resize-none h-28" placeholder="Текст сообщения... {name} для персонализации"
                        value={form.message_text}
                        onChange={e => setForm({...form, message_text: e.target.value})}/>
            </FormField>
            <FormField label="URL оффера (для трекинга)">
              <input className="input" placeholder="https://your-offer.com/..." value={form.offer_url}
                     onChange={e => setForm({...form, offer_url: e.target.value})}/>
            </FormField>
          </div>
          <div>
            <FormField label={`Каналы-источники (${form.target_channels.length} выбрано)`}>
              <div className="border border-border rounded-lg max-h-36 overflow-y-auto divide-y divide-border">
                {channels.length === 0
                  ? <p className="text-xs font-mono text-muted p-3">Нет каналов</p>
                  : channels.slice(0, 20).map(ch => (
                    <label key={ch.id} className="flex items-center gap-2 px-3 py-2 cursor-pointer hover:bg-surface2">
                      <input type="checkbox" className="accent-accent"
                             checked={form.target_channels.includes(ch.username)}
                             onChange={() => toggleChannel(ch.username)}/>
                      <span className="text-xs font-mono text-[#e8eaf0]">@{ch.username}</span>
                      {ch.subscribers && <span className="text-[10px] text-muted ml-auto">{(ch.subscribers/1000).toFixed(0)}K</span>}
                    </label>
                  ))
                }
              </div>
            </FormField>
            <FormField label="Аккаунт-отправитель">
              <select className="input" value={form.sender_account_ids[0] || ''}
                      onChange={e => setForm({...form, sender_account_ids: e.target.value ? [+e.target.value] : []})}>
                <option value="">Авто (ротация)</option>
                {accounts.map(a => (
                  <option key={a.id} value={a.id}>
                    {a.username ? `@${a.username}` : a.phone} — {a.status}
                  </option>
                ))}
              </select>
            </FormField>
            <div className="grid grid-cols-2 gap-3">
              <FormField label="Макс. получателей">
                <input className="input" type="number" placeholder="Все" value={form.max_recipients}
                       onChange={e => setForm({...form, max_recipients: e.target.value})}/>
              </FormField>
              <FormField label="Задержка (сек)">
                <input className="input" type="number" value={form.delay_between}
                       onChange={e => setForm({...form, delay_between: e.target.value})}/>
              </FormField>
            </div>
          </div>
        </div>
        <button className="btn-primary w-full justify-center mt-2" onClick={handleCreate}>
          <Send size={14}/> Создать рассылку
        </button>
      </Modal>
    </Layout>
  )
}
