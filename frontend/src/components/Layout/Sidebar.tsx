import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard, LineChart, FlaskConical, Wallet,
  Bot, Settings, Brain, X,
} from 'lucide-react';

const navItems = [
  { to: '/', icon: LayoutDashboard, label: '仪表盘' },
  { to: '/trading', icon: LineChart, label: '交易' },
  { to: '/strategy', icon: FlaskConical, label: '策略实验室' },
  { to: '/intelligence', icon: Brain, label: '情报聚合' },
  { to: '/portfolio', icon: Wallet, label: '投资组合' },
  { to: '/agents', icon: Bot, label: 'Agent 监控' },
  { to: '/settings', icon: Settings, label: '设置' },
];

interface SidebarProps {
  onClose?: () => void;
}

export default function Sidebar({ onClose }: SidebarProps) {
  return (
    <aside className="w-64 md:w-56 sidebar-glass flex flex-col h-screen">
      <div className="p-4 border-b border-surface-300/50 flex items-center justify-between">
        <h1 className="text-base md:text-lg font-bold flex items-center gap-2 text-primary">
          <span className="w-2.5 h-2.5 bg-accent-green rounded-full animate-pulse" />
          交易系统
        </h1>
        {onClose && (
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg hover:bg-surface-300/50 text-secondary md:hidden"
          >
            <X size={18} />
          </button>
        )}
      </div>

      <nav className="flex-1 p-2 space-y-1">
        {navItems.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === '/'}
            onClick={onClose}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all duration-150 ${
                isActive
                  ? 'bg-accent-blue/10 text-accent-blue'
                  : 'text-secondary hover:text-primary hover:bg-surface-300/50'
              }`
            }
          >
            <item.icon size={18} />
            {item.label}
          </NavLink>
        ))}
      </nav>

      <div className="p-3 border-t border-surface-300/50">
        <div className="text-xs text-tertiary">v1.0.0 · 多交易所</div>
      </div>
    </aside>
  );
}
