import React from 'react';
import { Link } from 'react-router-dom';
import { useJobStore } from '../../store/jobStore';
import { useThemeStore } from '../../store/themeStore';

interface TopBarProps {
  projectName?: string;
  projectId?: string;
  activeJobId?: string | null;
}

export const TopBar: React.FC<TopBarProps> = ({ projectName, projectId, activeJobId }) => {
  const { progress, status, stage } = useJobStore();
  const theme = useThemeStore((s) => s.theme);
  const toggleTheme = useThemeStore((s) => s.toggleTheme);

  const jobProgress = activeJobId ? (progress[activeJobId] ?? 0) : null;
  const jobStatus = activeJobId ? status[activeJobId] : null;
  const jobStage = activeJobId ? stage[activeJobId] : null;

  const handleLogout = () => {
    localStorage.removeItem('iqwave_token');
    window.location.href = '/login';
  };

  return (
    <header className="topbar">
      {/* Breadcrumb */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flex: 1 }}>
        <Link to="/" style={{ color: 'var(--text-muted)', textDecoration: 'none', fontSize: '0.8rem' }}>
          Dashboard
        </Link>
        {projectName && (
          <>
            <span style={{ color: 'var(--text-muted)', fontSize: '0.8rem' }}>/</span>
            <span style={{ color: 'var(--text-primary)', fontSize: '0.8rem', fontWeight: 500 }}>
              {projectName}
            </span>
          </>
        )}
      </div>

      {/* Job progress strip */}
      {activeJobId && jobStatus && jobStatus !== 'complete' && jobStatus !== 'failed' && (
        <div style={{
          display: 'flex',
          alignItems: 'center',
          gap: '0.75rem',
          background: 'var(--bg-elevated)',
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius-md)',
          padding: '0.35rem 0.875rem',
          minWidth: 240,
        }}>
          <div className="spinner" style={{ width: 12, height: 12 }} />
          <div style={{ flex: 1 }}>
            <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)', marginBottom: 3 }}>
              {jobStage ? `Stage: ${jobStage}` : 'Processing…'} — {jobProgress}%
            </div>
            <div className="progress-bar" style={{ height: 2 }}>
              <div className="progress-bar-fill" style={{ width: `${jobProgress}%` }} />
            </div>
          </div>
        </div>
      )}

      {/* WS indicator */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.375rem', fontSize: '0.7rem', color: 'var(--text-muted)' }}>
        <span style={{ width: 6, height: 6, borderRadius: '50%', background: 'var(--accent-signal)', display: 'inline-block', boxShadow: 'var(--glow-signal)' }} />
        LIVE
      </div>

      <button
        className="btn btn-ghost btn-sm"
        onClick={toggleTheme}
        title={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
        aria-label={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
      >
        {theme === 'dark' ? '☀' : '☾'} {theme === 'dark' ? 'Light' : 'Dark'}
      </button>

      <button className="btn btn-ghost btn-sm" onClick={handleLogout}>
        Sign out
      </button>
    </header>
  );
};
