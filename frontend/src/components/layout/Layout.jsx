import { NavLink, useLocation } from 'react-router-dom'
import {
  LayoutDashboard, Radio, Send, Users, BarChart3,
  Link2, Bot, Globe, Settings, Zap, ChevronRight, Calculator, Flame
} from 'lucide-react'

const NAV = [
  { label: 'Главное', items: [
    { to: '/',          icon: LayoutDashboard, label: 'Обзор',      badge: 'Live', badgeColor: 'green' },
    { to: '/channels',  icon: Radio,           label: 'Каналы',     badge: null },
    { to: '/discover',  icon: Globe,           label: 'Поиск',      badge: 'New', badgeColor: 'purple' },
  ]},
  { label: 'Работа', items: [
    { to: '/campaigns', icon: Send,     label: 'Рассылки',   badge: null },
    { to: '/offers',    icon: Zap,      label: 'Офферы',     badge: null },
    { to: '/funnels',   icon: Bot,      label: 'Воронки',    badge: null },
    { to: '/tracker',   icon: Link2,    label: 'Трекер',     badge: null },
    { to: '/analytics', icon: BarChart3, label: 'Аналитика', badge: null },
    { to: '/roi',       icon: Calculator, label: 'ROI',      badge: null },
  ]},
  { label: 'Система', items: [
    { to: '/accounts',  icon: Users,    label: 'Аккаунты',   badge: null },
    { to: '/warmup',    icon: Flame,    label: 'Прогрев',    badge: null },
    { to: '/settings',  icon: Settings, label: 'Настройки',  badge: null },
  ]},
]

const badgeClass = {
  green:  'bg-green/10 text-green border border-green/25',
  purple: 'bg-accent3/10 text-purple-400 border border-accent3/25',
  red:    'bg-red/10 text-red border border-red/25',
  blue:   'bg-accent/10 text-accent border border-accent/25',
}

export function Sidebar() {
  return (
    <aside className="fixed left-0 top-0 bottom-0 w-[220px] bg-surface border-r border-border flex flex-col z-50">
      {/* Logo */}
      <div className="px-5 py-6 border-b border-border">
        <div className="text-2xl font-black tracking-tighter bg-gradient-to-r from-accent to-accent3 bg-clip-text text-transparent">
          TGArb
        </div>
        <div className="text-[10px] font-mono text-muted uppercase tracking-[3px] mt-0.5">
          Arbitrage Panel
        </div>
      </div>

      {/* Nav */}
      <nav className="flex-1 overflow-y-auto py-4 px-3 space-y-5">
        {NAV.map(section => (
          <div key={section.label}>
            <div className="text-[10px] font-mono text-muted uppercase tracking-[2px] px-2 mb-2">
              {section.label}
            </div>
            <div className="space-y-0.5">
              {section.items.map(item => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === '/'}
                  className={({ isActive }) =>
                    `flex items-center gap-2.5 px-3 py-2.5 rounded-lg text-sm font-semibold transition-all group
                     ${isActive
                       ? 'bg-accent/8 border border-accent/20 text-accent'
                       : 'text-muted hover:text-[#e8eaf0] hover:bg-surface2 border border-transparent'
                     }`
                  }
                >
                  <item.icon size={15} />
                  <span className="flex-1">{item.label}</span>
                  {item.badge && (
                    <span className={`text-[10px] font-mono font-bold px-1.5 py-0.5 rounded ${badgeClass[item.badgeColor]}`}>
                      {item.badge}
                    </span>
                  )}
                </NavLink>
              ))}
            </div>
          </div>
        ))}
      </nav>

      {/* Footer */}
      <div className="px-5 py-4 border-t border-border">
        <div className="flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-green pulse-dot" />
          <span className="text-xs font-mono text-muted">Сервис активен</span>
        </div>
        <div className="text-[10px] font-mono text-muted/60 mt-1">12 потоков · 3 прокси</div>
      </div>
    </aside>
  )
}

export function Topbar({ title, subtitle, actions }) {
  return (
    <header className="sticky top-0 z-40 flex items-center justify-between px-8 py-4
                        border-b border-border bg-bg/80 backdrop-blur-md">
      <div>
        <h1 className="text-lg font-black tracking-tight">{title}</h1>
        {subtitle && <p className="text-xs font-mono text-muted mt-0.5">{subtitle}</p>}
      </div>
      <div className="flex items-center gap-3">
        <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-full
                        bg-green/10 border border-green/25 text-green text-[11px] font-mono font-semibold">
          <span className="w-1.5 h-1.5 rounded-full bg-green pulse-dot" />
          LIVE
        </div>
        {actions}
      </div>
    </header>
  )
}

export function Layout({ children }) {
  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <main className="ml-[220px] flex-1 relative z-10">
        {children}
      </main>
    </div>
  )
}
