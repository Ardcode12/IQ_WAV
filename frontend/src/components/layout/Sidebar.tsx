import React from 'react';
import { Link, useLocation } from 'react-router-dom';

interface SidebarProps {
  projectId?: string;
}

const NAV_ITEMS = [
  { path: '/', label: 'Dashboard', icon: '▦' },
  { path: '/new', label: 'New Analysis', icon: '＋' },
  { path: '/settings', label: 'Settings', icon: '⚙' },
];

const WORKSPACE_TABS = [
  { path: 'spectral',     label: 'Spectral',     icon: '〰' },
  { path: 'constellation', label: 'Constellation', icon: '✦' },
  { path: 'demod',        label: 'Demodulate',    icon: '◎' },
  { path: 'fec',          label: 'FEC / Interleave', icon: '⧖' },
  { path: 'bitstream',    label: 'Bitstream',     icon: '⋯' },
  { path: 'export',       label: 'Export',        icon: '↓' },
];

export const Sidebar: React.FC<SidebarProps> = ({ projectId }) => {
  const location = useLocation();

  return (
    <aside className="sidebar">
      {/* Logo */}
      <div style={{ padding: '0.875rem 1rem 0.75rem', borderBottom: '1px solid var(--border)', marginBottom: '0.5rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.625rem' }}>
          <svg width="22" height="22" viewBox="0 0 22 22" fill="none" style={{ color: 'var(--accent-signal)' }}>
            <rect width="22" height="22" rx="5" fill="currentColor" fillOpacity="0.12"/>
            <path d="M3 11 Q5.5 5 8 11 Q10.5 17 13 11 Q15.5 5 19 11" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" fill="none"/>
          </svg>
          <span style={{ fontWeight: 700, fontSize: '0.9rem', letterSpacing: '-0.01em' }}>IQ_Wave</span>
        </div>
        <div style={{ fontSize: '0.65rem', color: 'var(--text-muted)', marginTop: '0.2rem', fontFamily: 'var(--font-mono)' }}>
          RF Signal Analysis
        </div>
      </div>

      {/* Main nav */}
      <nav>
        {NAV_ITEMS.map((item) => (
          <Link
            key={item.path}
            to={item.path}
            className={`nav-link ${location.pathname === item.path ? 'active' : ''}`}
          >
            <span style={{ fontSize: '0.875rem', width: 16, textAlign: 'center' }}>{item.icon}</span>
            {item.label}
          </Link>
        ))}
      </nav>

      {/* Workspace sub-nav when inside a project */}
      {projectId && (
        <>
          <div className="divider" style={{ margin: '0.75rem 1rem' }} />
          <div style={{ padding: '0 1rem 0.375rem', fontSize: '0.65rem', fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.08em', color: 'var(--text-muted)' }}>
            Workspace
          </div>
          <nav>
            {WORKSPACE_TABS.map((tab) => {
              const fullPath = `/workspace/${projectId}/${tab.path}`;
              const isActive = location.pathname === fullPath;
              return (
                <Link
                  key={tab.path}
                  to={fullPath}
                  className={`nav-link ${isActive ? 'active' : ''}`}
                >
                  <span style={{ fontSize: '0.875rem', width: 16, textAlign: 'center' }}>{tab.icon}</span>
                  {tab.label}
                </Link>
              );
            })}
          </nav>
        </>
      )}

      {/* Footer */}
      <div style={{ position: 'absolute', bottom: 0, left: 0, right: 0, padding: '0.75rem 1rem', borderTop: '1px solid var(--border)' }}>
        <div style={{ fontSize: '0.65rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>v1.0.0</div>
      </div>
    </aside>
  );
};
