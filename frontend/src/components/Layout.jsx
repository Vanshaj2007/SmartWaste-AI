import { NavLink } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  BrainCircuit,
  LayoutDashboard,
  MapPin,
  Recycle,
  Settings,
  Trash2,
} from 'lucide-react';

const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/bins', label: 'Waste Bins', icon: Trash2 },
  { to: '/predictions', label: 'Prediction Centre', icon: BrainCircuit },
  { to: '/routes', label: 'Route Optimizer', icon: MapPin },
  { to: '/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/settings', label: 'Settings & Info', icon: Settings },
];

export default function Layout({ children }) {
  return (
    <div className="app-shell">
      <aside className="sidebar" aria-label="Primary Navigation">
        <div className="brand">
          <div className="brand-icon">
            <Recycle size={20} />
          </div>
          <div>
            <div className="brand-title">SmartWaste AI</div>
            <div className="brand-sub">Collection & Routing</div>
          </div>
        </div>

        <nav className="nav-list">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`}
            >
              <Icon size={17} />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.88rem', color: 'var(--text-secondary)' }}>
            <Activity size={16} color="var(--accent)" />
            <span>Municipal Waste Planning Prototype</span>
          </div>
          <span className="sim-pill" title="Initial prototype uses synthetic/simulated sensor records">
            Simulated Sensor Mode
          </span>
        </header>
        <main className="content">{children}</main>
      </div>
    </div>
  );
}
