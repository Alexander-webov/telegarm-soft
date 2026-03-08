import { useEffect, useState } from 'react'
import { Plus, Upload, RefreshCw, Settings, Trash2, Wifi, WifiOff, AlertTriangle, CheckCircle2 } from 'lucide-react'
import toast from 'react-hot-toast'
import { Layout, Topbar } from '../components/layout/Layout'
import { Modal, FormField, Badge, ProgressBar, Toggle, Spinner, Empty } from '../components/ui'
import { accountsApi, proxiesApi } from '../api/client'

const STATUS_MAP = {
  active:   { label: 'Активен',  color: 'green',  icon: CheckCircle2 },
  warming:  { label: 'Прогрев',  color: 'yellow', icon: RefreshCw },
  limited:  { label: 'Лимит',   color: 'red',    icon: AlertTriangle },
  banned:   { label: 'Бан',     color: 'red',    icon: WifiOff },
  offline:  { label: 'Офлайн',  color: 'purple', icon: WifiOff },
}

function AccountCard({ account, onDelete, onConnect, onUpload }) {
  const st = STATUS_MAP[account.status] || STATUS_MAP.offline
  const pct = account.daily_limit > 0 ? (account.sent_today / account.daily_limit) * 100 : 0
  const barColor = pct > 80 ? '#ff4757' : pct > 50 ? '#ffd32a' : '#00ff9d'

  return (
    <div className="card p-4 flex items-center gap-4 hover:border-accent/20 transition-colors">
      {/* Avatar */}
      <div className="w-10 h-10 rounded-full bg-gradient-to-br from-accent3 to-accent
                       flex items-center justify-center text-sm font-black text-black flex-shrink-0">
        {(account.username || account.phone || '?').slice(0,1).toUpperCase()}
      </div>

      {/* Info */}
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 mb-0.5">
          <span className="font-bold text-sm">{account.username ? `@${account.username}` : account.phone}</span>
          <Badge color={st.color}>{st.label}</Badge>
          {account.is_warmed && <Badge color="green">Прогрет</Badge>}
        </div>
        <div className="text-xs font-mono text-muted mb-2">
          {account.phone} · Прокси #{account.proxy_id ?? '—'} · Лимит {account.daily_limit}/д
        </div>
        <div className="flex items-center gap-2">
          <ProgressBar value={account.sent_today} max={account.daily_limit} color={barColor} className="flex-1" />
          <span className="text-[10px] font-mono text-muted w-16 text-right">
            {account.sent_today}/{account.daily_limit}
          </span>
        </div>
      </div>

      {/* Actions */}
      <div className="flex gap-2 flex-shrink-0">
        <label className="cursor-pointer">
          <input type="file" className="hidden" accept=".session"
                 onChange={e => e.target.files[0] && onUpload(account.id, e.target.files[0])} />
          <button className="btn-ghost text-xs px-3 py-1.5" onClick={e => e.currentTarget.previousSibling?.click()}>
            <Upload size={13} /> Session
          </button>
        </label>
        <button className="btn-ghost text-xs px-3 py-1.5" onClick={() => onConnect(account.id)}>
          <Wifi size={13} />
        </button>
        <button className="btn-ghost text-xs px-3 py-1.5 hover:border-red hover:text-red"
                onClick={() => onDelete(account.id)}>
          <Trash2 size={13} />
        </button>
      </div>
    </div>
  )
}

function ProxyCard({ proxy, onDelete }) {
  const pingColor = !proxy.ping_ms ? '#5a5f72' : proxy.ping_ms < 50 ? '#00ff9d' : proxy.ping_ms < 150 ? '#ffd32a' : '#ff4757'
  return (
    <div className="flex items-center justify-between bg-surface2 border border-border rounded-lg px-4 py-3">
      <div>
        <div className="text-sm font-bold">{proxy.country ?? '??'}-{proxy.proxy_type?.toUpperCase()}</div>
        <div className="text-xs font-mono text-muted">{proxy.host}:{proxy.port} · {proxy.proxy_type}</div>
      </div>
      <div className="flex items-center gap-3">
        {proxy.ping_ms != null ? (
          <span className="text-xs font-mono font-bold" style={{ color: pingColor }}>{proxy.ping_ms}ms</span>
        ) : (
          <span className="text-xs font-mono text-muted">—</span>
        )}
        <Badge color={proxy.is_active ? 'green' : 'red'}>{proxy.is_active ? 'OK' : 'Down'}</Badge>
        <button className="text-muted hover:text-red transition-colors" onClick={() => onDelete(proxy.id)}>
          <Trash2 size={14} />
        </button>
      </div>
    </div>
  )
}

export default function Accounts() {
  const [accounts, setAccounts] = useState([])
  const [proxies, setProxies]   = useState([])
  const [loading, setLoading]   = useState(true)
  const [addOpen, setAddOpen]   = useState(false)
  const [proxyOpen, setProxyOpen] = useState(false)

  const [form, setForm]       = useState({ phone: '', daily_limit: 50, delay_min: 20, delay_max: 60 })
  const [proxyForm, setProxy] = useState({ host: '', port: 1080, proxy_type: 'socks5', username: '', password: '', country: '' })

  const load = async () => {
    setLoading(true)
    const [a, p] = await Promise.all([accountsApi.list().catch(() => []), proxiesApi.list().catch(() => [])])
    setAccounts(a); setProxies(p); setLoading(false)
  }

  useEffect(() => { load() }, [])

  const handleAdd = async () => {
    try {
      await accountsApi.create(form)
      toast.success('Аккаунт добавлен')
      setAddOpen(false)
      load()
    } catch { toast.error('Ошибка') }
  }

  const handleDelete = async (id) => {
    await accountsApi.delete(id)
    toast.success('Удалён')
    load()
  }

  const handleConnect = async (id) => {
    await accountsApi.connect(id)
    toast.success('Подключение...')
  }

  const handleUpload = async (id, file) => {
    await accountsApi.uploadSession(id, file)
    toast.success('Session загружен!')
    load()
  }

  const handleAddProxy = async () => {
    try {
      await proxiesApi.create({ ...proxyForm, port: Number(proxyForm.port) })
      toast.success('Прокси добавлен')
      setProxyOpen(false)
      load()
    } catch { toast.error('Ошибка') }
  }

  const handleCheckProxies = async () => {
    await proxiesApi.checkAll()
    toast.success('Проверка запущена')
  }

  return (
    <Layout>
      <Topbar
        title="Аккаунты"
        subtitle={`${accounts.filter(a => a.status === 'active').length} активных`}
        actions={
          <div className="flex gap-2">
            <button className="btn-ghost" onClick={handleCheckProxies}><RefreshCw size={14}/> Прокси</button>
            <button className="btn-ghost" onClick={() => setProxyOpen(true)}><Plus size={14}/> Прокси</button>
            <button className="btn-primary" onClick={() => setAddOpen(true)}><Plus size={14}/> Аккаунт</button>
          </div>
        }
      />

      <div className="p-8">
        <div className="grid grid-cols-3 gap-5">

          {/* Accounts list */}
          <div className="col-span-2 space-y-3">
            <div className="text-xs font-mono text-muted uppercase tracking-widest mb-3">
              Telegram аккаунты ({accounts.length})
            </div>
            {loading ? (
              <div className="flex justify-center py-12"><Spinner/></div>
            ) : accounts.length === 0 ? (
              <div className="card">
                <Empty icon={Users} text="Нет аккаунтов. Добавь первый."
                  action={<button className="btn-primary" onClick={() => setAddOpen(true)}><Plus size={14}/> Добавить</button>} />
              </div>
            ) : (
              accounts.map(acc => (
                <AccountCard key={acc.id} account={acc}
                  onDelete={handleDelete} onConnect={handleConnect} onUpload={handleUpload}/>
              ))
            )}
          </div>

          {/* Right: Proxies + Warmup settings */}
          <div className="space-y-5">
            <div className="card">
              <div className="px-4 py-3 border-b border-border text-sm font-bold">Прокси ({proxies.length})</div>
              <div className="p-4 space-y-2 max-h-64 overflow-y-auto">
                {proxies.length === 0
                  ? <p className="text-xs font-mono text-muted text-center py-4">Нет прокси</p>
                  : proxies.map(p => <ProxyCard key={p.id} proxy={p} onDelete={async id => { await proxiesApi.delete(id); load() }}/>)
                }
              </div>
            </div>

            <div className="card p-4">
              <div className="text-sm font-bold mb-4">Антидетект</div>
              <div className="space-y-3">
                {[
                  { label: 'Авто-ротация аккаунтов', on: true },
                  { label: 'Рандомизация задержек',  on: true },
                  { label: 'Авто-восстановление',    on: true },
                  { label: 'Режим прогрева',         on: false },
                ].map(s => (
                  <div key={s.label} className="flex items-center justify-between">
                    <span className="text-xs text-[#8890a8]">{s.label}</span>
                    <Toggle checked={s.on} onChange={() => {}} />
                  </div>
                ))}
              </div>
            </div>

            {/* Warmup info */}
            <div className="card p-4">
              <div className="text-sm font-bold mb-3">Прогрев аккаунтов</div>
              <div className="text-xs text-muted space-y-2">
                <p>Новые аккаунты автоматически прогреваются 3–7 дней перед рассылкой:</p>
                <div className="bg-surface2 rounded-lg p-3 font-mono text-[11px] space-y-1">
                  <div className="text-accent">День 1–2: читаем каналы</div>
                  <div className="text-yellow">День 3–4: пишем в чаты</div>
                  <div className="text-green">День 5–7: готов к рассылке</div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Add Account Modal */}
      <Modal open={addOpen} onClose={() => setAddOpen(false)} title="Добавить аккаунт">
        <FormField label="Номер телефона">
          <input className="input" placeholder="+79991234567" value={form.phone}
                 onChange={e => setForm({...form, phone: e.target.value})}/>
        </FormField>
        <FormField label="Лимит сообщений в день">
          <input className="input" type="number" value={form.daily_limit}
                 onChange={e => setForm({...form, daily_limit: +e.target.value})}/>
        </FormField>
        <div className="grid grid-cols-2 gap-3">
          <FormField label="Задержка мин (сек)">
            <input className="input" type="number" value={form.delay_min}
                   onChange={e => setForm({...form, delay_min: +e.target.value})}/>
          </FormField>
          <FormField label="Задержка макс (сек)">
            <input className="input" type="number" value={form.delay_max}
                   onChange={e => setForm({...form, delay_max: +e.target.value})}/>
          </FormField>
        </div>
        <div className="bg-surface2 rounded-lg p-3 text-xs font-mono text-muted mb-4">
          После добавления загрузи .session файл (Telethon/Pyrogram)
        </div>
        <button className="btn-primary w-full justify-center" onClick={handleAdd}>
          <Plus size={14}/> Добавить аккаунт
        </button>
      </Modal>

      {/* Add Proxy Modal */}
      <Modal open={proxyOpen} onClose={() => setProxyOpen(false)} title="Добавить прокси">
        <div className="grid grid-cols-3 gap-3">
          <div className="col-span-2">
            <FormField label="Host">
              <input className="input" placeholder="192.168.1.1" value={proxyForm.host}
                     onChange={e => setProxy({...proxyForm, host: e.target.value})}/>
            </FormField>
          </div>
          <FormField label="Port">
            <input className="input" type="number" value={proxyForm.port}
                   onChange={e => setProxy({...proxyForm, port: e.target.value})}/>
          </FormField>
        </div>
        <FormField label="Тип">
          <select className="input" value={proxyForm.proxy_type}
                  onChange={e => setProxy({...proxyForm, proxy_type: e.target.value})}>
            <option value="socks5">SOCKS5</option>
            <option value="http">HTTP</option>
            <option value="socks4">SOCKS4</option>
          </select>
        </FormField>
        <div className="grid grid-cols-2 gap-3">
          <FormField label="Username">
            <input className="input" placeholder="(необязательно)" value={proxyForm.username}
                   onChange={e => setProxy({...proxyForm, username: e.target.value})}/>
          </FormField>
          <FormField label="Password">
            <input className="input" type="password" value={proxyForm.password}
                   onChange={e => setProxy({...proxyForm, password: e.target.value})}/>
          </FormField>
        </div>
        <FormField label="Страна (RU, UA, NL...)">
          <input className="input" placeholder="RU" value={proxyForm.country}
                 onChange={e => setProxy({...proxyForm, country: e.target.value.toUpperCase()})}/>
        </FormField>
        <button className="btn-primary w-full justify-center" onClick={handleAddProxy}>
          <Plus size={14}/> Добавить прокси
        </button>
      </Modal>
    </Layout>
  )
}
