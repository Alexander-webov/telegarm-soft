import { useEffect, useState } from 'react'
import { Plus, Bot, Play, Trash2, ChevronRight, MessageSquare, HelpCircle, ExternalLink, GripVertical, CheckCircle2 } from 'lucide-react'
import toast from 'react-hot-toast'
import { Layout, Topbar } from '../components/layout/Layout'
import { Modal, FormField, Badge, Spinner, Empty, ProgressBar } from '../components/ui'
import { funnelsApi } from '../api/client'

const STEP_TYPES = [
  { id: 'message',  label: 'Сообщение',   icon: MessageSquare,  color: '#00e5ff', desc: 'Бот отправляет текст' },
  { id: 'question', label: 'Вопрос',      icon: HelpCircle,     color: '#ff6b35', desc: 'Бот задаёт вопрос с кнопками' },
  { id: 'redirect', label: 'Редирект',    icon: ExternalLink,   color: '#00ff9d', desc: 'Перенаправить на оффер' },
]

const PRESET_FUNNELS = [
  {
    name: 'Крипто оффер',
    steps: [
      { type: 'message',  text: '👋 Привет! Знаешь как зарабатывать на крипте?', delay: 0 },
      { type: 'question', text: 'Есть ли у тебя опыт в трейдинге?', options: ['Да, есть', 'Новичок', 'Хочу узнать'], delay: 1 },
      { type: 'message',  text: '🔥 Отлично! У нас есть топовый оффер специально для тебя', delay: 2 },
      { type: 'redirect', text: 'Получить оффер →', url: 'https://your-offer.com', delay: 1 },
    ],
  },
  {
    name: 'Беттинг воронка',
    steps: [
      { type: 'message',  text: '⚽ Привет! Ставишь на спорт?', delay: 0 },
      { type: 'question', text: 'Какой бюджет обычно ставишь?', options: ['До 1000₽', '1000-5000₽', '5000₽+'], delay: 1 },
      { type: 'message',  text: '💰 У нас есть эксклюзивный бонус 200% на первый депозит!', delay: 2 },
      { type: 'redirect', text: 'Получить бонус →', url: 'https://bet-offer.com', delay: 1 },
    ],
  },
]

function StepCard({ step, index, onUpdate, onDelete }) {
  const type = STEP_TYPES.find(t => t.id === step.type) || STEP_TYPES[0]
  const Icon = type.icon

  return (
    <div className="flex gap-3">
      {/* Timeline */}
      <div className="flex flex-col items-center">
        <div className="w-8 h-8 rounded-lg flex items-center justify-center text-xs font-black"
             style={{ background: `${type.color}18`, color: type.color }}>
          {index + 1}
        </div>
        <div className="w-0.5 flex-1 mt-1" style={{ background: `${type.color}30` }}/>
      </div>

      {/* Card */}
      <div className="flex-1 card p-4 mb-3 hover:border-accent/20 transition-colors">
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-2">
            <Icon size={14} style={{ color: type.color }}/>
            <span className="text-xs font-mono font-bold" style={{ color: type.color }}>{type.label}</span>
          </div>
          <button onClick={onDelete} className="text-muted hover:text-red transition-colors">
            <Trash2 size={13}/>
          </button>
        </div>

        <textarea
          className="input resize-none text-xs mb-2 h-16"
          placeholder={type.id === 'message' ? 'Текст сообщения...' : type.id === 'question' ? 'Текст вопроса...' : 'Текст кнопки...'}
          value={step.text || ''}
          onChange={e => onUpdate({ ...step, text: e.target.value })}
        />

        {step.type === 'question' && (
          <div>
            <div className="text-[10px] font-mono text-muted mb-1">Варианты ответов (через запятую)</div>
            <input className="input text-xs"
              placeholder="Да, Нет, Может быть"
              value={(step.options || []).join(', ')}
              onChange={e => onUpdate({ ...step, options: e.target.value.split(',').map(s => s.trim()).filter(Boolean) })}
            />
          </div>
        )}

        {step.type === 'redirect' && (
          <input className="input text-xs" placeholder="https://your-offer.com"
            value={step.url || ''}
            onChange={e => onUpdate({ ...step, url: e.target.value })}
          />
        )}

        <div className="flex items-center gap-2 mt-2">
          <span className="text-[10px] font-mono text-muted">Задержка:</span>
          <input type="number" className="input text-xs w-16 py-1" value={step.delay || 0}
            onChange={e => onUpdate({ ...step, delay: +e.target.value })}/>
          <span className="text-[10px] font-mono text-muted">сек</span>
        </div>
      </div>
    </div>
  )
}

export default function Funnels() {
  const [funnels, setFunnels]   = useState([])
  const [loading, setLoading]   = useState(true)
  const [open, setOpen]         = useState(false)
  const [selected, setSelected] = useState(null)

  const [form, setForm] = useState({
    name: '',
    offer_url: '',
    steps: [],
  })

  const load = async () => {
    setLoading(true)
    const f = await funnelsApi.list().catch(() => [])
    setFunnels(f); setLoading(false)
  }

  useEffect(() => { load() }, [])

  const handleCreate = async () => {
    if (!form.name) { toast.error('Введи название'); return }
    try {
      await funnelsApi.create(form)
      toast.success('Воронка создана')
      setOpen(false); load()
    } catch { toast.error('Ошибка') }
  }

  const loadPreset = (preset) => {
    setForm(f => ({ ...f, name: preset.name, steps: preset.steps }))
    toast.success(`Загружен пресет: ${preset.name}`)
  }

  const addStep = (type) => {
    setForm(f => ({
      ...f,
      steps: [...f.steps, { type, text: '', delay: 2 }]
    }))
  }

  const updateStep = (i, updated) => {
    setForm(f => ({ ...f, steps: f.steps.map((s, idx) => idx === i ? updated : s) }))
  }

  const deleteStep = (i) => {
    setForm(f => ({ ...f, steps: f.steps.filter((_, idx) => idx !== i) }))
  }

  return (
    <Layout>
      <Topbar
        title="Воронки"
        subtitle="Бот-прелендинги · aiogram 3"
        actions={<button className="btn-primary" onClick={() => setOpen(true)}><Plus size={14}/> Создать воронку</button>}
      />
      <div className="p-8">
        {loading ? (
          <div className="flex justify-center py-16"><Spinner/></div>
        ) : funnels.length === 0 ? (
          <div className="space-y-4">
            <div className="card">
              <Empty icon={Bot} text="Нет воронок"
                action={<button className="btn-primary" onClick={() => setOpen(true)}><Plus size={14}/> Создать</button>}/>
            </div>
            {/* Bot info */}
            <div className="card p-5">
              <div className="font-bold text-sm mb-3">Как работают воронки</div>
              <div className="grid grid-cols-3 gap-4 text-xs text-muted">
                {[
                  { step: '1', text: 'Пользователь нажимает /start в боте' },
                  { step: '2', text: 'Бот ведёт по шагам: вопросы → квалификация' },
                  { step: '3', text: 'Финал: редирект на оффер с UTM-трекингом' },
                ].map(s => (
                  <div key={s.step} className="flex gap-3">
                    <div className="w-7 h-7 rounded-full bg-accent/10 text-accent flex items-center justify-center text-xs font-black flex-shrink-0">
                      {s.step}
                    </div>
                    <span className="leading-relaxed">{s.text}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-3 gap-4">
            {funnels.map(f => (
              <div key={f.id} className="card p-5 hover:border-accent/20 transition-colors cursor-pointer"
                   onClick={() => setSelected(f)}>
                <div className="flex items-start justify-between mb-3">
                  <div>
                    <div className="font-bold text-sm">{f.name}</div>
                    <div className="text-xs font-mono text-muted mt-0.5">{(f.steps || []).length} шагов</div>
                  </div>
                  <Badge color={f.is_active ? 'green' : 'purple'}>{f.is_active ? 'Активна' : 'Выкл'}</Badge>
                </div>

                <div className="space-y-1 mb-4">
                  {(f.steps || []).slice(0, 3).map((s, i) => {
                    const type = STEP_TYPES.find(t => t.id === s.type) || STEP_TYPES[0]
                    return (
                      <div key={i} className="flex items-center gap-2 text-xs">
                        <span className="w-1.5 h-1.5 rounded-full flex-shrink-0" style={{ background: type.color }}/>
                        <span className="text-muted truncate">{s.text || type.label}</span>
                      </div>
                    )
                  })}
                  {(f.steps?.length || 0) > 3 && (
                    <div className="text-[10px] font-mono text-muted">+{f.steps.length - 3} шагов</div>
                  )}
                </div>

                <div className="grid grid-cols-2 gap-2 pt-3 border-t border-border">
                  <div>
                    <div className="text-xs font-mono text-muted">Старты</div>
                    <div className="text-sm font-bold text-accent">{f.total_starts}</div>
                  </div>
                  <div>
                    <div className="text-xs font-mono text-muted">CR</div>
                    <div className="text-sm font-bold text-green">{f.cr ?? 0}%</div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Create Modal */}
      <Modal open={open} onClose={() => setOpen(false)} title="Конструктор воронки" wide>
        {/* Presets */}
        <div className="flex gap-2 mb-4">
          <span className="text-xs font-mono text-muted self-center">Пресеты:</span>
          {PRESET_FUNNELS.map(p => (
            <button key={p.name} className="btn-ghost text-xs px-3 py-1.5" onClick={() => loadPreset(p)}>
              {p.name}
            </button>
          ))}
        </div>

        <div className="grid grid-cols-2 gap-5">
          <div>
            <FormField label="Название воронки">
              <input className="input" placeholder="Крипто воронка #1" value={form.name}
                     onChange={e => setForm({...form, name: e.target.value})}/>
            </FormField>
            <FormField label="URL оффера (финальный редирект)">
              <input className="input" placeholder="https://your-offer.com" value={form.offer_url}
                     onChange={e => setForm({...form, offer_url: e.target.value})}/>
            </FormField>

            {/* Add step buttons */}
            <div className="text-[11px] font-mono text-muted uppercase tracking-widest mb-2">Добавить шаг</div>
            <div className="flex flex-col gap-2">
              {STEP_TYPES.map(t => (
                <button key={t.id} className="flex items-center gap-2.5 px-3 py-2 rounded-lg bg-surface2 border border-border
                                              hover:border-accent/30 transition-all text-left"
                        onClick={() => addStep(t.id)}>
                  <t.icon size={14} style={{ color: t.color }}/>
                  <div>
                    <div className="text-xs font-bold" style={{ color: t.color }}>{t.label}</div>
                    <div className="text-[10px] font-mono text-muted">{t.desc}</div>
                  </div>
                </button>
              ))}
            </div>
          </div>

          <div>
            <div className="text-[11px] font-mono text-muted uppercase tracking-widest mb-2">
              Шаги воронки ({form.steps.length})
            </div>
            <div className="max-h-[400px] overflow-y-auto pr-1">
              {form.steps.length === 0 ? (
                <div className="text-xs font-mono text-muted text-center py-8 border border-dashed border-border rounded-xl">
                  Добавь шаги слева →
                </div>
              ) : (
                form.steps.map((step, i) => (
                  <StepCard key={i} step={step} index={i}
                    onUpdate={(u) => updateStep(i, u)}
                    onDelete={() => deleteStep(i)}
                  />
                ))
              )}
            </div>
          </div>
        </div>

        <button className="btn-primary w-full justify-center mt-4" onClick={handleCreate}>
          <Bot size={14}/> Создать воронку
        </button>
      </Modal>
    </Layout>
  )
}
