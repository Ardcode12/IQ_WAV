import React, { useState, useCallback } from 'react';
import { useDropzone } from 'react-dropzone';
import { useNavigate } from 'react-router-dom';
import { useCreateProject, useUploadFile, useStartAnalysis } from '../api/hooks';

const ACCEPTED_TYPES = {
  'audio/wav': ['.wav'],
  'application/octet-stream': ['.iq', '.bin', '.raw', '.complex', '.sigmf-data'],
};

const formatBytes = (b: number): string => {
  if (b < 1024) return `${b} B`;
  if (b < 1048576) return `${(b / 1024).toFixed(1)} KB`;
  return `${(b / 1048576).toFixed(1)} MB`;
};

export const NewAnalysisPage: React.FC = () => {
  const navigate = useNavigate();
  const createProject = useCreateProject();
  const uploadFile = useUploadFile();
  const startAnalysis = useStartAnalysis();

  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState('');
  const [centerFreq, setCenterFreq] = useState('');
  const [sampleRate, setSampleRate] = useState('');
  const [notes, setNotes] = useState('');
  const [step, setStep] = useState<'upload' | 'meta' | 'submitting'>('upload');
  const [error, setError] = useState<string | null>(null);

  const onDrop = useCallback((accepted: File[]) => {
    if (accepted[0]) {
      setFile(accepted[0]);
      setName(accepted[0].name.replace(/\.[^.]+$/, ''));
      setStep('meta');
      setError(null);
    }
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: ACCEPTED_TYPES,
    maxFiles: 1,
    onDropRejected: () => setError('Unsupported file type. Use .wav or .iq/.bin/.raw'),
  });

  const handleSubmit = async () => {
    if (!file) return;
    setStep('submitting');
    setError(null);
    try {
      // 1. Create project record
      const project = await createProject.mutateAsync({ name: name || file.name });

      // 2. Upload file
      await uploadFile.mutateAsync({
        projectId: project.id,
        file,
        meta: {
          name,
          known_center_freq: centerFreq ? parseFloat(centerFreq) * 1e6 : undefined,
          known_sample_rate: sampleRate ? parseFloat(sampleRate) * 1e3 : undefined,
          notes: notes || undefined,
        },
      });

      // 3. Auto-kick detect job
      const job = await startAnalysis.mutateAsync(project.id);

      // 4. Navigate to workspace
      navigate(`/workspace/${project.id}/spectral`);
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : 'Upload failed';
      setError(msg);
      setStep('meta');
    }
  };

  return (
    <div className="animate-fade-in" style={{ maxWidth: 700, margin: '0 auto' }}>
      <div style={{ marginBottom: '2rem' }}>
        <h1 style={{ marginBottom: '0.375rem' }}>New Analysis</h1>
        <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem' }}>
          Upload a signal capture to begin parameter detection and demodulation.
        </p>
      </div>

      {/* Step indicator */}
      <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '2rem', alignItems: 'center' }}>
        {(['upload', 'meta', 'submitting'] as const).map((s, i) => (
          <React.Fragment key={s}>
            <div style={{
              width: 28, height: 28, borderRadius: '50%',
              background: step === s ? 'var(--accent-signal)' : (i < ['upload', 'meta', 'submitting'].indexOf(step) ? 'rgba(57,255,136,0.2)' : 'var(--bg-elevated)'),
              border: `2px solid ${step === s ? 'var(--accent-signal)' : 'var(--border)'}`,
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              fontSize: '0.75rem', fontWeight: 700,
              color: step === s ? 'var(--text-inverse)' : 'var(--text-muted)',
              transition: 'all 0.3s',
            }}>
              {i + 1}
            </div>
            {i < 2 && <div style={{ flex: 1, height: 1, background: 'var(--border)' }} />}
          </React.Fragment>
        ))}
      </div>

      {/* Drop zone */}
      <div className="panel" style={{ marginBottom: '1.25rem' }}>
        <div className="panel-header">
          <span className="panel-title">Signal File</span>
          {file && <span className="badge badge-signal">Loaded</span>}
        </div>

        <div {...getRootProps()} className={`dropzone ${isDragActive ? 'active' : ''}`}>
          <input {...getInputProps()} />
          {file ? (
            <div>
              <div style={{ fontSize: '2rem', marginBottom: '0.5rem' }}>✓</div>
              <div style={{ fontWeight: 600, color: 'var(--accent-signal)', marginBottom: '0.25rem' }}>
                {file.name}
              </div>
              <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                {formatBytes(file.size)} — click or drop to replace
              </div>
            </div>
          ) : (
            <div>
              <div className="dropzone-icon" style={{ fontSize: '2.5rem', marginBottom: '0.75rem' }}>〰</div>
              <div style={{ fontWeight: 600, marginBottom: '0.375rem', color: isDragActive ? 'var(--accent-signal)' : 'var(--text-primary)' }}>
                {isDragActive ? 'Drop signal file here' : 'Drag & drop a signal file'}
              </div>
              <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                Supports <code style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem' }}>.wav</code>,{' '}
                <code style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem' }}>.iq</code>,{' '}
                <code style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem' }}>.bin</code>,{' '}
                <code style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem' }}>.raw</code>
                {' '}— SigMF metadata auto-detected
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Metadata form — shown after file selected */}
      {(step === 'meta' || step === 'submitting') && (
        <div className="panel animate-fade-in" style={{ marginBottom: '1.25rem' }}>
          <div className="panel-header">
            <span className="panel-title">Signal Metadata</span>
            <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>Optional — improves detection accuracy</span>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div className="form-group">
              <label className="form-label">Project Name</label>
              <input
                className="form-input"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. VHF-capture-433MHz"
              />
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
              <div className="form-group">
                <label className="form-label">Center Frequency (MHz)</label>
                <input
                  className="form-input"
                  type="number"
                  value={centerFreq}
                  onChange={(e) => setCenterFreq(e.target.value)}
                  placeholder="e.g. 433.920"
                  step="0.001"
                />
              </div>
              <div className="form-group">
                <label className="form-label">Sample Rate (kS/s)</label>
                <input
                  className="form-input"
                  type="number"
                  value={sampleRate}
                  onChange={(e) => setSampleRate(e.target.value)}
                  placeholder="e.g. 2048"
                />
              </div>
            </div>

            <div className="form-group">
              <label className="form-label">Notes</label>
              <textarea
                className="form-textarea"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Capture conditions, target description, known protocol…"
                rows={3}
              />
            </div>
          </div>
        </div>
      )}

      {error && (
        <div style={{ background: 'rgba(255,92,92,0.1)', border: '1px solid var(--status-error)', borderRadius: 'var(--radius-md)', padding: '0.875rem 1rem', color: 'var(--status-error)', fontSize: '0.8rem', marginBottom: '1rem' }}>
          {error}
        </div>
      )}

      {/* Action */}
      {step !== 'upload' && (
        <button
          className="btn btn-primary btn-lg"
          onClick={handleSubmit}
          disabled={step === 'submitting' || !file}
          style={{ width: '100%' }}
        >
          {step === 'submitting' ? (
            <><div className="spinner" style={{ width: 14, height: 14 }} /> Uploading & starting analysis…</>
          ) : (
            'Upload & Begin Analysis →'
          )}
        </button>
      )}
    </div>
  );
};
