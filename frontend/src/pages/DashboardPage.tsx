import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useProjects, useDeleteProject } from '../api/hooks';
import { formatDistanceToNow } from 'date-fns';
import type { ProjectSummary } from '../types';

const StatusBadge: React.FC<{ status: string | null }> = ({ status }) => {
  if (!status) return <span className="badge badge-neutral">No jobs</span>;
  return <span className={`badge badge-${status}`}>{status.toUpperCase()}</span>;
};

const formatBytes = (b: number | null): string => {
  if (!b) return '—';
  if (b < 1024) return `${b} B`;
  if (b < 1048576) return `${(b / 1024).toFixed(1)} KB`;
  return `${(b / 1048576).toFixed(1)} MB`;
};

const ProjectCard: React.FC<{ project: ProjectSummary; onDelete: (id: string) => void }> = ({ project, onDelete }) => {
  const navigate = useNavigate();
  const isProcessing = project.latest_job_status === 'processing';

  return (
    <div
      className="panel animate-fade-in"
      style={{ cursor: 'pointer', transition: 'border-color 0.15s, box-shadow 0.15s', position: 'relative' }}
      onClick={() => navigate(`/workspace/${project.id}/spectral`)}
      onMouseEnter={(e) => {
        (e.currentTarget as HTMLDivElement).style.borderColor = 'var(--border-focus)';
        (e.currentTarget as HTMLDivElement).style.boxShadow = 'var(--glow-signal)';
      }}
      onMouseLeave={(e) => {
        (e.currentTarget as HTMLDivElement).style.borderColor = 'var(--border)';
        (e.currentTarget as HTMLDivElement).style.boxShadow = 'none';
      }}
    >
      {/* Header row */}
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', marginBottom: '0.75rem' }}>
        <div>
          <h3 style={{ fontSize: '0.9rem', fontWeight: 600, marginBottom: '0.2rem' }}>{project.name}</h3>
          <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
            {project.source_filename}
          </div>
        </div>
        <StatusBadge status={project.latest_job_status} />
      </div>

      {/* Metrics grid */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.5rem', marginBottom: '0.875rem' }}>
        <div className="metric-block">
          <span className="readout-label">Type</span>
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', color: 'var(--accent-data)', textTransform: 'uppercase' }}>
            {project.file_type}
          </span>
        </div>
        <div className="metric-block">
          <span className="readout-label">Size</span>
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', color: 'var(--text-primary)' }}>
            {formatBytes(project.file_size_bytes)}
          </span>
        </div>
        <div className="metric-block">
          <span className="readout-label">Modulation</span>
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', color: project.detected_modulation ? 'var(--accent-signal)' : 'var(--text-muted)' }}>
            {project.detected_modulation ?? '—'}
          </span>
        </div>
      </div>

      {project.known_center_freq && (
        <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)', marginBottom: '0.5rem' }}>
          Center: {(project.known_center_freq / 1e6).toFixed(3)} MHz
        </div>
      )}

      {/* Processing indicator */}
      {isProcessing && (
        <div style={{ marginBottom: '0.5rem' }}>
          <div className="progress-bar">
            <div className="progress-bar-fill" style={{ width: '60%', animation: 'scan 1.5s ease-in-out infinite' }} />
          </div>
        </div>
      )}

      {/* Footer */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', paddingTop: '0.625rem', borderTop: '1px solid var(--border)' }}>
        <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>
          {formatDistanceToNow(new Date(project.created_at), { addSuffix: true })}
        </span>
        <button
          className="btn btn-ghost btn-sm"
          style={{ color: 'var(--status-error)', padding: '0.2rem 0.5rem', fontSize: '0.7rem' }}
          onClick={(e) => { e.stopPropagation(); onDelete(project.id); }}
        >
          Delete
        </button>
      </div>
    </div>
  );
};

export const DashboardPage: React.FC = () => {
  const { data: projects, isLoading, error } = useProjects();
  const deleteProject = useDeleteProject();
  const navigate = useNavigate();
  const [filter, setFilter] = useState<string>('all');

  const filtered = projects?.filter((p) => {
    if (filter === 'all') return true;
    return p.latest_job_status === filter;
  });

  return (
    <div className="animate-fade-in">
      {/* Page header */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1.5rem' }}>
        <div>
          <h1 style={{ fontSize: '1.375rem', fontWeight: 700, marginBottom: '0.25rem' }}>Analysis Projects</h1>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>
            {projects?.length ?? 0} project{projects?.length !== 1 ? 's' : ''} — RF signal captures
          </p>
        </div>
        <Link to="/new" className="btn btn-primary">
          <span>＋</span> New Analysis
        </Link>
      </div>

      {/* Filter tabs */}
      <div className="tab-bar" style={{ marginBottom: '1.25rem' }}>
        {['all', 'queued', 'processing', 'complete', 'failed'].map((f) => (
          <button key={f} className={`tab ${filter === f ? 'active' : ''}`} onClick={() => setFilter(f)}>
            {f === 'all' ? 'All' : f.charAt(0).toUpperCase() + f.slice(1)}
            {f !== 'all' && projects && (
              <span style={{ marginLeft: '0.375rem', opacity: 0.6 }}>
                ({projects.filter((p) => p.latest_job_status === f).length})
              </span>
            )}
          </button>
        ))}
      </div>

      {/* Content */}
      {isLoading && (
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: 200, gap: '0.75rem', color: 'var(--text-secondary)' }}>
          <div className="spinner" /> Loading projects…
        </div>
      )}

      {error && (
        <div style={{ background: 'rgba(255,92,92,0.1)', border: '1px solid var(--status-error)', borderRadius: 'var(--radius-md)', padding: '1rem', color: 'var(--status-error)' }}>
          Failed to load projects. Is the backend running?
        </div>
      )}

      {!isLoading && !error && filtered?.length === 0 && (
        <div style={{ textAlign: 'center', padding: '4rem 2rem', color: 'var(--text-muted)' }}>
          <div style={{ fontSize: '2.5rem', marginBottom: '1rem', opacity: 0.4 }}>〰</div>
          <h3 style={{ fontWeight: 500, marginBottom: '0.5rem', color: 'var(--text-secondary)' }}>
            {filter === 'all' ? 'No projects yet' : `No ${filter} projects`}
          </h3>
          {filter === 'all' && (
            <Link to="/new" className="btn btn-primary" style={{ marginTop: '1rem', display: 'inline-flex' }}>
              Upload your first signal
            </Link>
          )}
        </div>
      )}

      {filtered && filtered.length > 0 && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(320px, 1fr))', gap: '1rem' }}>
          {filtered.map((project) => (
            <ProjectCard
              key={project.id}
              project={project}
              onDelete={(id) => deleteProject.mutate(id)}
            />
          ))}
        </div>
      )}

      <style>{`
        @keyframes scan {
          0% { width: 0%; margin-left: 0; }
          50% { width: 60%; margin-left: 20%; }
          100% { width: 0%; margin-left: 100%; }
        }
      `}</style>
    </div>
  );
};
