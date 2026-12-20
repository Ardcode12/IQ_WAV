import React, { useState } from 'react';
import { useSyncWords, useCreateSyncWord, useDeleteSyncWord } from '../api/hooks';

export const SettingsPage: React.FC = () => {
  const { data: syncWords, isLoading } = useSyncWords();
  const createSyncWord = useCreateSyncWord();
  const deleteSyncWord = useDeleteSyncWord();

  const [newName, setNewName] = useState('');
  const [newPattern, setNewPattern] = useState('');
  const [newDesc, setNewDesc] = useState('');
  const [formError, setFormError] = useState('');

  const handleCreate = async () => {
    if (!newName.trim() || !newPattern.trim()) {
      setFormError('Name and bit pattern are required.');
      return;
    }
    if (!/^[01]+$/.test(newPattern)) {
      setFormError('Bit pattern must contain only 0s and 1s.');
      return;
    }
    setFormError('');
    await createSyncWord.mutateAsync({ name: newName, bit_pattern: newPattern, description: newDesc || undefined });
    setNewName(''); setNewPattern(''); setNewDesc('');
  };

  return (
    <div className="animate-fade-in" style={{ maxWidth: 760 }}>
      <div style={{ marginBottom: '2rem' }}>
        <h1 style={{ marginBottom: '0.375rem' }}>Settings</h1>
        <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem' }}>
          Manage sync word library and analysis defaults.
        </p>
      </div>

      {/* Sync word library */}
      <div className="panel" style={{ marginBottom: '1.25rem' }}>
        <div className="panel-header">
          <span className="panel-title">Sync Word Library</span>
          <span className="badge badge-neutral">{syncWords?.length ?? 0} entries</span>
        </div>

        {/* Add new */}
        <div style={{ background: 'var(--bg-elevated)', borderRadius: 'var(--radius-md)', padding: '1rem', border: '1px solid var(--border)', marginBottom: '1rem' }}>
          <div style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-secondary)', textTransform: 'uppercase', letterSpacing: '0.06em', marginBottom: '0.75rem' }}>
            Add Sync Word
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '0.75rem', marginBottom: '0.75rem' }}>
            <div className="form-group">
              <label className="form-label">Name</label>
              <input className="form-input" value={newName} onChange={(e) => setNewName(e.target.value)} placeholder="e.g. AX.25 Flag" />
            </div>
            <div className="form-group">
              <label className="form-label">Bit Pattern (binary string)</label>
              <input className="form-input" value={newPattern} onChange={(e) => setNewPattern(e.target.value)} placeholder="01111110" style={{ fontFamily: 'var(--font-mono)', letterSpacing: '0.1em' }} />
            </div>
          </div>
          <div className="form-group" style={{ marginBottom: '0.75rem' }}>
            <label className="form-label">Description (optional)</label>
            <input className="form-input" value={newDesc} onChange={(e) => setNewDesc(e.target.value)} placeholder="Protocol / frame delimiter description" />
          </div>
          {formError && <div style={{ color: 'var(--status-error)', fontSize: '0.75rem', marginBottom: '0.625rem' }}>{formError}</div>}
          <button className="btn btn-primary btn-sm" onClick={handleCreate} disabled={createSyncWord.isPending}>
            {createSyncWord.isPending ? 'Adding…' : '＋ Add Sync Word'}
          </button>
        </div>

        {/* List */}
        {isLoading ? (
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: 'var(--text-muted)', fontSize: '0.8rem' }}>
            <div className="spinner" style={{ width: 12, height: 12 }} /> Loading…
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
            {syncWords?.map((sw) => (
              <div key={sw.id} style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', padding: '0.625rem 0.875rem', background: 'var(--bg-elevated)', borderRadius: 'var(--radius-md)', border: '1px solid var(--border)' }}>
                <div style={{ flex: 1 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.625rem' }}>
                    <span style={{ fontWeight: 600, fontSize: '0.8rem' }}>{sw.name}</span>
                    {!sw.user_id && <span className="badge badge-data" style={{ fontSize: '0.6rem' }}>Global</span>}
                  </div>
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: 'var(--accent-signal)', letterSpacing: '0.05em', marginTop: '0.1rem' }}>
                    {sw.bit_pattern.slice(0, 32)}{sw.bit_pattern.length > 32 ? '…' : ''}
                    <span style={{ color: 'var(--text-muted)', marginLeft: '0.5rem' }}>({sw.bit_pattern.length} bits)</span>
                  </div>
                  {sw.description && <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', marginTop: '0.1rem' }}>{sw.description}</div>}
                </div>
                {sw.user_id && (
                  <button
                    className="btn btn-ghost btn-sm"
                    style={{ color: 'var(--status-error)', flexShrink: 0 }}
                    onClick={() => deleteSyncWord.mutate(sw.id)}
                  >
                    Delete
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* About */}
      <div className="panel">
        <div className="panel-header"><span className="panel-title">About</span></div>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
          {[
            ['Version', '1.0.0'],
            ['DSP Engine', 'NumPy / SciPy'],
            ['FEC', 'scikit-commpy / reedsolo'],
            ['Job Queue', 'Celery + Redis'],
          ].map(([label, val]) => (
            <div key={label} className="metric-block">
              <span className="readout-label">{label}</span>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', color: 'var(--text-primary)' }}>{val}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
