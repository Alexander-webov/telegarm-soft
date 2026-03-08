// TrackerPage.jsx
import { useEffect, useState } from 'react'
import { Link2, Plus, Copy } from 'lucide-react'
import toast from 'react-hot-toast'
import { Layout, Topbar } from '../components/layout/Layout'
import { Modal, FormField, Badge } from '../components/ui'
import { trackerApi } from '../api/client'

export function TrackerPage() {
  const [links, setLinks] = useState([])
  const [open, setOpen] = useState(false)
  const [form, setForm] = useState({ destination_url: '', channel_username: '' })

  const load = () => trackerApi.links().then(setLinks).catch(() => {})
  useEffect(() => { load() }, [])

  const handleCreate = async () => {
    try {
      await trackerApi.createLink(form)
      toast.success('Ссылка создана')
      setOpen(false); load()
    } catch { toast.error('Ошибка') }
  }

  return (
    <Layout>
      <Topbar title="Трекер" subtitle="UTM-ссылки · Клики · Постбэки"
        actions={<button className="btn-primary" onClick={() => setOpen(true)}><Plus size={14}/> Создать ссылку</button>}/>
      <div className="p-8">
        <div className="card overflow-hidden">
          <table className="w-full">
            <thead>
              <tr className="border-b border-border">
                {['Slug','Destination','Клики','Кампания',''].map(h => (
                  <th key={h} className="px-4 py-3 text-left text-[10px] font-mono text-muted uppercase tracking-wider">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {links.map(l => (
                <tr key={l.id} className="hover:bg-surface2/50">
                  <td className="px-4 py-3 font-mono text-xs text-accent">{l.slug}</td>
                  <td className="px-4 py-3 text-xs text-muted truncate max-w-xs">{l.destination_url}</td>
                  <td className="px-4 py-3 font-mono text-xs text-green">{l.clicks}</td>
                  <td className="px-4 py-3 text-xs">{l.campaign_id ? `#${l.campaign_id}` : '—'}</td>
                  <td className="px-4 py-3">
                    <button className="btn-ghost text-xs px-2 py-1"
                            onClick={() => { navigator.clipboard.writeText(l.short_url); toast.success('Скопировано!') }}>
                      <Copy size={12}/>
                    </button>
                  </td>
                </tr>
              ))}
              {links.length === 0 && (
                <tr><td colSpan={5} className="px-4 py-12 text-center text-xs font-mono text-muted">Нет ссылок</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
      <Modal open={open} onClose={() => setOpen(false)} title="Создать UTM-ссылку">
        <FormField label="Destination URL">
          <input className="input" placeholder="https://your-offer.com/..." value={form.destination_url}
                 onChange={e => setForm({...form, destination_url: e.target.value})}/>
        </FormField>
        <FormField label="Канал (необязательно)">
          <input className="input" placeholder="@cryptowhales" value={form.channel_username}
                 onChange={e => setForm({...form, channel_username: e.target.value})}/>
        </FormField>
        <button className="btn-primary w-full justify-center" onClick={handleCreate}>
          <Link2 size={14}/> Создать
        </button>
      </Modal>
    </Layout>
  )
}

// FunnelsPage.jsx
import { Bot } from 'lucide-react'
export function FunnelsPage() {
  return (
    <Layout>
      <Topbar title="Воронки" subtitle="Бот-прелендинги · aiogram 3"/>
      <div className="p-8">
        <div className="card p-8 text-center">
          <div className="w-16 h-16 rounded-2xl bg-surface2 border border-border flex items-center justify-center mx-auto mb-4">
            <Bot size={28} className="text-muted"/>
          </div>
          <div className="font-bold mb-2">Воронки управляются через Telegram бота</div>
          <p className="text-sm text-muted max-w-sm mx-auto">
            Запусти бота командой <code className="text-accent font-mono">/start</code> и он проведёт лида через воронку.
            Конфигурация — в <code className="text-accent font-mono">bot/main.py</code>
          </p>
        </div>
      </div>
    </Layout>
  )
}

// SettingsPage.jsx
import { Settings } from 'lucide-react'
export function SettingsPage() {
  return (
    <Layout>
      <Topbar title="Настройки" subtitle="Конфигурация сервиса"/>
      <div className="p-8">
        <div className="card p-6 max-w-xl">
          <div className="text-sm font-bold mb-4">Постбэк URL для CPA-сетей</div>
          <div className="bg-surface2 rounded-lg p-3 font-mono text-xs text-accent break-all mb-6">
            https://yourdomain.com/postback?sub_id={'{sub_id}'}&event=lead&payout={'{payout}'}
          </div>
          <div className="text-sm font-bold mb-4">Трекер редиректов</div>
          <div className="bg-surface2 rounded-lg p-3 font-mono text-xs text-green break-all">
            https://yourdomain.com/r/{'{slug}'}
          </div>
        </div>
      </div>
    </Layout>
  )
}
