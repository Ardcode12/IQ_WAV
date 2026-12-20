import React, { useEffect, useRef, useState } from 'react';
import { useParams, Navigate, useNavigate } from 'react-router-dom';
import {
  useProject, useDetectedParameters, useSpectrogram,
  useAnalysisResults, useStartAnalysis, useStartDemod, useStartIdentify,
  useStartDeinterleave, useStartFECDecode, useStartCorrelate,
  useSyncWords,
} from '../api/hooks';
import { useJobStore } from '../store/jobStore';
import apiClient from '../api/client';
import { WaterfallPlot } from '../components/plots/WaterfallPlot';
import { PSDPlot } from '../components/plots/PSDPlot';
import { ConstellationPlot } from '../components/plots/ConstellationPlot';
import { DetectedParamsPanel, ConfidenceBar } from '../components/panels/DetectedParamsPanel';
import { BitstreamView } from '../components/panels/BitstreamView';
import { SpectralDetailsView } from '../components/panels/SpectralDetailsView';
import { ConstellationDetailsView } from '../components/panels/ConstellationDetailsView';
import type { ConstellationPoint, MlPrediction, Job, SignalIdentification } from '../types';

type Tab = 'spectral' | 'constellation' | 'demod' | 'fec' | 'bitstream' | 'export';

export const WorkspacePage: React.FC = () => {
  const { id: projectId, tab } = useParams<{ id: string; tab: Tab }>();
  const navigate = useNavigate();
  const activeTab = (tab as Tab) || 'spectral';

  const { data: project } = useProject(projectId!);
  const { data: params, refetch: refetchParams } = useDetectedParameters(projectId!);
  const { data: specData } = useSpectrogram(projectId!, !!params);
  const { data: results, refetch: refetchResults } = useAnalysisResults(projectId!);

  const startAnalysis = useStartAnalysis();
  const startDemod = useStartDemod();
  const startIdentify = useStartIdentify();
  const startDeinterleave = useStartDeinterleave();
  const startFEC = useStartFECDecode();
  const startCorrelate = useStartCorrelate();
  const { data: syncWords } = useSyncWords();

  const { connectJob, progress, status, constellation } = useJobStore();
  const [activeJobId, setActiveJobId] = useState<string | null>(null);

  // Demod form state
  const [demodMod, setDemodMod] = useState('BPSK');
  const [demodSymRate, setDemodSymRate] = useState('');

  // FEC form state
  const [fecScheme, setFecScheme] = useState('viterbi');

  // Deinterleave form state
  const [ilScheme, setIlScheme] = useState('block');
  const [ilRows, setIlRows] = useState('8');
  const [ilCols, setIlCols] = useState('8');

  // Correlate state
  const [selectedSyncWords, setSelectedSyncWords] = useState<string[]>([]);
  const [customPattern, setCustomPattern] = useState('');
  const [corrThreshold, setCorrThreshold] = useState('0.8');

  // Sync job WS when a new job starts
  useEffect(() => {
    if (activeJobId) {
      connectJob(activeJobId);
    }
  }, [activeJobId, connectJob]);

  // Refetch results/params when a job completes (async/Celery mode)
  useEffect(() => {
    if (activeJobId && status[activeJobId] === 'complete') {
      refetchParams();
      refetchResults();
      setActiveJobId(null);
    }
  }, [activeJobId, status, refetchParams, refetchResults]);

  // Sync dev mode: jobs return already complete, so refresh immediately
  // instead of waiting for a WebSocket that needs Redis.
  const settleJob = (job: Job, opts?: { params?: boolean }) => {
    if (job.status === 'complete' || job.status === 'failed') {
      refetchResults();
      if (opts?.params) refetchParams();
    } else {
      setActiveJobId(job.id);
    }
  };

  // V3 ML modulation result (from the detect stage)
  const detectResult = results?.find((r) => r.stage === 'detect');
  const mlResult = (detectResult?.result_data?.ml as MlPrediction | undefined) ?? null;

  // FEC / interleaving identification result
  const identifyResult = results?.find((r) => r.stage === 'identify');
  const identification = (identifyResult?.result_data as SignalIdentification | undefined) ?? null;

  // Default the demodulator to the ML prediction (once, when it first arrives)
  const demodModInitialized = useRef(false);
  useEffect(() => {
    if (!demodModInitialized.current && params?.modulation_type && params.modulation_type !== 'Unknown') {
      setDemodMod(params.modulation_type);
      demodModInitialized.current = true;
    }
  }, [params?.modulation_type]);

  // Autofill FEC / de-interleave forms once identification completes
  const identifyApplied = useRef(false);
  useEffect(() => {
    if (identifyApplied.current || !identification?.found) return;
    const fecType = identification.fec.type;
    if (fecType === 'convolutional') setFecScheme('viterbi');
    else if (fecType === 'reed_solomon') setFecScheme('reed_solomon');

    const ilType = identification.interleaving.type;
    if (['block', 'convolutional', 'diagonal', 'pseudo_random'].includes(ilType)) setIlScheme(ilType);
    const p = identification.interleaving.params as { rows?: number; cols?: number };
    if (p?.rows) setIlRows(String(p.rows));
    if (p?.cols) setIlCols(String(p.cols));

    identifyApplied.current = true;
  }, [identification]);

  // Get demod result
  const demodResult = results?.find((r) => r.stage === 'demod');
  const demodBits: string = (demodResult?.result_data?.bits as string) ?? '';
  const demodConstellation: ConstellationPoint[] =
    constellation.length > 0
      ? constellation
      : ((demodResult?.result_data?.constellation as ConstellationPoint[]) ?? []);

  // Get correlate result
  const corrResult = results?.find((r) => r.stage === 'correlate');
  const corrSegments = (corrResult?.result_data?.annotated_segments as any[]) ?? [];

  // Override handlers
  const handleModulationOverride = (val: string) => setDemodMod(val);

  const jobProgress = activeJobId ? (progress[activeJobId] ?? 0) : null;
  const jobStatus = activeJobId ? status[activeJobId] : null;

  const runAnalysis = async () => {
    const job = await startAnalysis.mutateAsync(projectId!);
    settleJob(job, { params: true });
  };

  const runDemod = async () => {
    const job = await startDemod.mutateAsync({
      projectId: projectId!,
      params: { modulation_type: demodMod, symbol_rate: demodSymRate ? parseFloat(demodSymRate) : undefined },
    });
    settleJob(job);
  };

  const runIdentify = async () => {
    const job = await startIdentify.mutateAsync({ projectId: projectId! });
    settleJob(job);
  };

  const runDeinterleave = async () => {
    const job = await startDeinterleave.mutateAsync({
      projectId: projectId!,
      params: { scheme: ilScheme, rows: parseInt(ilRows), cols: parseInt(ilCols) },
    });
    settleJob(job);
  };

  const runFEC = async () => {
    const job = await startFEC.mutateAsync({ projectId: projectId!, params: { scheme: fecScheme } });
    settleJob(job);
  };

  const runCorrelate = async () => {
    const job = await startCorrelate.mutateAsync({
      projectId: projectId!,
      params: {
        sync_word_ids: selectedSyncWords,
        custom_patterns: customPattern ? [customPattern] : [],
        threshold: parseFloat(corrThreshold),
      },
    });
    settleJob(job);
  };

  const handleExport = async (e: React.MouseEvent<HTMLAnchorElement>, href: string, ext: string) => {
    e.preventDefault();
    try {
      const res = await apiClient.get(href, { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const a = document.createElement('a');
      a.href = url;
      const cd = res.headers['content-disposition'];
      let filename = `iqwave_export.${ext}`;
      if (cd && cd.includes('filename=')) {
        filename = cd.split('filename=')[1].replace(/"/g, '');
      }
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err: any) {
      console.error('Export failed:', err);
      alert(err.response?.status === 404 ? 'No data available for export yet. Run analysis/demodulation first.' : 'Export failed.');
    }
  };

  if (!projectId) return <Navigate to="/" />;

  return (
    <div className="animate-fade-in">
      {/* Page header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
        <div>
          <h2 style={{ marginBottom: '0.2rem' }}>{project?.name ?? '…'}</h2>
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', color: 'var(--text-muted)' }}>
            {project?.source_filename}
          </span>
        </div>
        <div style={{ display: 'flex', gap: '0.625rem', alignItems: 'center' }}>
          {jobStatus === 'processing' && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.75rem', color: 'var(--accent-signal)' }}>
              <div className="spinner" style={{ width: 12, height: 12 }} />
              {jobProgress}%
            </div>
          )}
          <button className="btn btn-primary btn-sm" onClick={runAnalysis} disabled={startAnalysis.isPending}>
            {startAnalysis.isPending ? '…' : '⟳ Detect Parameters'}
          </button>
        </div>
      </div>

      <div className="workspace-layout">
        {/* ── Main plot area ── */}
        <div className="workspace-plots">

          {/* Tab bar */}
          <div className="tab-bar">
            {([
              ['spectral', '〰 Spectral'],
              ['constellation', '✦ Constellation'],
              ['demod', '◎ Demodulate'],
              ['fec', '⧖ FEC / Interleave'],
              ['bitstream', '⋯ Bitstream'],
              ['export', '↓ Export'],
            ] as [Tab, string][]).map(([t, label]) => (
              <button
                key={t}
                className={`tab ${activeTab === t ? 'active' : ''}`}
                onClick={() => navigate(`/workspace/${projectId}/${t}`)}
              >
                {label}
              </button>
            ))}
          </div>

          {/* ─ Spectral ─ */}
          {activeTab === 'spectral' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
              <div className="plot-container">
                <div className="plot-header">
                  <span className="plot-title">Waterfall / Spectrogram</span>
                  <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                    {specData?.spectrogram_times?.length ?? 0} frames
                  </span>
                </div>
                <div className="plot-body">
                  {specData?.spectrogram_matrix?.length > 0 ? (
                    <WaterfallPlot
                      freqs={specData.spectrogram_freqs}
                      times={specData.spectrogram_times}
                      matrix={specData.spectrogram_matrix}
                      height={320}
                    />
                  ) : (
                    <div style={{ height: 320, display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-muted)', flexDirection: 'column', gap: '0.75rem' }}>
                      <span style={{ fontSize: '2rem', opacity: 0.3 }}>〰</span>
                      <span style={{ fontSize: '0.8rem' }}>No spectrogram data — click "Detect Parameters"</span>
                      <button className="btn btn-secondary btn-sm" onClick={runAnalysis}>Run Detection</button>
                    </div>
                  )}
                </div>
              </div>

              <div className="plot-container">
                <div className="plot-header">
                  <span className="plot-title">Power Spectral Density</span>
                  <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>Welch method</span>
                </div>
                <div className="plot-body">
                  {specData?.psd_freqs?.length > 0 ? (
                    <PSDPlot
                      freqs={specData.psd_freqs}
                      powers={specData.psd_powers}
                      height={200}
                      centerFreq={project?.known_center_freq ?? undefined}
                    />
                  ) : (
                    <div style={{ height: 200, display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-muted)', fontSize: '0.8rem' }}>
                      Run detection to compute PSD
                    </div>
                  )}
                </div>
              </div>

              {/* Enhanced Spectral Metrics & Characterization */}
              <SpectralDetailsView
                specData={specData}
                params={params ?? null}
                sampleRate={params?.sample_rate_estimate ?? project?.known_sample_rate ?? 48000}
                knownCenterFreq={project?.known_center_freq ?? undefined}
              />
            </div>
          )}

          {/* ─ Constellation ─ */}
          {activeTab === 'constellation' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
              <div className="plot-container">
                <div className="plot-header">
                  <span className="plot-title">I/Q Constellation Diagram</span>
                  <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>
                    {demodConstellation.length.toLocaleString()} points
                  </span>
                </div>
                <div className="plot-body">
                  <ConstellationPlot
                    points={demodConstellation}
                    modulation={params?.modulation_type ?? demodMod}
                    height={420}
                  />
                </div>
              </div>

              {/* Vector Signal Analysis & Oscilloscope Waveform */}
              <ConstellationDetailsView
                points={demodConstellation}
                modulation={params?.modulation_type ?? demodMod}
                symbolRate={params?.symbol_rate ?? 4800}
              />
            </div>
          )}

          {/* ─ Demodulate ─ */}
          {activeTab === 'demod' && (
            <div className="panel">
              <div className="panel-header">
                <span className="panel-title">Demodulation Controls</span>
                {demodResult && <span className="badge badge-complete">Complete</span>}
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
                  <div className="form-group">
                    <label className="form-label">Modulation Scheme</label>
                    <select className="form-select" value={demodMod} onChange={(e) => setDemodMod(e.target.value)}>
                      {['BPSK', 'QPSK', '8PSK', 'CPFSK', 'GFSK', 'QAM16', 'QAM64', 'FSK2', 'FSK4'].map((m) => (
                        <option key={m} value={m}>{m}</option>
                      ))}
                    </select>
                    {params?.modulation_type && params.modulation_type !== demodMod && (
                      <div style={{ fontSize: '0.7rem', color: 'var(--status-warn)', marginTop: '0.25rem' }}>
                        Auto-detected: {params.modulation_type} ({Math.round((params.modulation_confidence ?? 0) * 100)}% conf.)
                        <button className="btn btn-ghost btn-sm" style={{ padding: '0 0.4rem', fontSize: '0.7rem' }}
                          onClick={() => setDemodMod(params.modulation_type!)}>Use detected</button>
                      </div>
                    )}
                  </div>
                  <div className="form-group">
                    <label className="form-label">Symbol Rate (Baud) — optional</label>
                    <input className="form-input" type="number" value={demodSymRate}
                      onChange={(e) => setDemodSymRate(e.target.value)}
                      placeholder={params?.symbol_rate ? String(Math.round(params.symbol_rate)) : 'Auto-detect'} />
                  </div>
                </div>
                <button className="btn btn-primary" onClick={runDemod} disabled={startDemod.isPending}>
                  {startDemod.isPending ? <><div className="spinner" style={{ width: 13, height: 13 }} /> Starting…</> : '▶ Run Demodulation'}
                </button>
                {demodResult?.result_data && (
                  <div style={{ background: 'var(--bg-elevated)', borderRadius: 'var(--radius-md)', padding: '0.875rem', border: '1px solid var(--border)', display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                    {([
                      ['Modulation', String(demodResult.result_data.modulation)],
                      ['Bit Count', Number(demodResult.result_data.bit_count).toLocaleString()],
                      ['Symbol Count', Number(demodResult.result_data.symbol_count).toLocaleString()],
                      ['EVM RMS', `${Number(demodResult.result_data.evm_rms).toFixed(1)}%`],
                    ] as [string, string][]).map(([label, val]) => (
                      <div key={label} className="metric-block">
                        <span className="readout-label">{label}</span>
                        <span className="readout readout-sm">{val as string}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}

          {/* ─ FEC / Interleave ─ */}
          {activeTab === 'fec' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              {/* Auto FEC / Interleaving identification (candidate testing) */}
              <div className="panel">
                <div className="panel-header">
                  <span className="panel-title">FEC / Interleaving Identification</span>
                  {identification?.found && <span className="badge badge-complete">Identified</span>}
                </div>
                <p style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginBottom: '0.75rem' }}>
                  Candidate testing on the demodulated bitstream — no manual scheme needed.
                </p>
                <button
                  className="btn btn-primary"
                  onClick={runIdentify}
                  disabled={startIdentify.isPending || !demodBits}
                >
                  {startIdentify.isPending
                    ? <><div className="spinner" style={{ width: 13, height: 13 }} /> Identifying…</>
                    : '▶ Auto-Identify FEC & Interleaving'}
                </button>

                {identification && (
                  <div style={{ marginTop: '1rem', display: 'flex', flexDirection: 'column', gap: '0.875rem' }}>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                      <div className="metric-block">
                        <span className="readout-label">FEC</span>
                        <span className="readout readout-sm">
                          {identification.fec.type}
                          {identification.fec.params?.rate ? ` · ${String(identification.fec.params.rate)}` : ''}
                        </span>
                        <ConfidenceBar value={identification.fec.confidence} />
                      </div>
                      <div className="metric-block">
                        <span className="readout-label">Interleaving</span>
                        <span className="readout readout-sm">{identification.interleaving.type}</span>
                        <ConfidenceBar value={identification.interleaving.confidence} />
                      </div>
                    </div>

                    {identification.payload.found ? (
                      <div style={{ background: 'var(--bg-elevated)', borderRadius: 'var(--radius-md)', padding: '0.75rem', border: '1px solid var(--border)' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.375rem' }}>
                          <span className="readout-label">Recovered Payload</span>
                          <span className="badge badge-signal" style={{ fontSize: '0.55rem' }}>SUCCESS</span>
                        </div>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', color: 'var(--accent-signal)', wordBreak: 'break-all' }}>
                          {identification.payload.text}
                        </div>
                      </div>
                    ) : (
                      <div style={{ fontSize: '0.75rem', color: 'var(--status-warn)' }}>
                        No readable payload recovered — FEC/interleaving may still be identified for binary or noisy data.
                      </div>
                    )}

                    {identification.candidates?.length > 0 && (
                      <div>
                        <span className="readout-label">Top candidates</span>
                        <div style={{ marginTop: '0.375rem', display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
                          {identification.candidates.slice(0, 4).map((c, i) => (
                            <div key={i} style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.68rem', color: 'var(--text-muted)' }}>
                              <span>{c.fec} + {c.interleaving}</span>
                              <span>{(c.score * 100).toFixed(1)}%</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>

              {/* De-interleave */}
              <div className="panel">
                <div className="panel-header"><span className="panel-title">De-Interleaver</span></div>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '1rem', marginBottom: '1rem' }}>
                  <div className="form-group">
                    <label className="form-label">Scheme</label>
                    <select className="form-select" value={ilScheme} onChange={(e) => setIlScheme(e.target.value)}>
                      {['block', 'convolutional', 'diagonal', 'pseudo_random'].map((s) => (
                        <option key={s} value={s}>{s.replace('_', ' ')}</option>
                      ))}
                    </select>
                  </div>
                  <div className="form-group">
                    <label className="form-label">Rows</label>
                    <input className="form-input" type="number" value={ilRows} onChange={(e) => setIlRows(e.target.value)} />
                  </div>
                  <div className="form-group">
                    <label className="form-label">Cols</label>
                    <input className="form-input" type="number" value={ilCols} onChange={(e) => setIlCols(e.target.value)} />
                  </div>
                </div>
                <button className="btn btn-secondary" onClick={runDeinterleave} disabled={startDeinterleave.isPending}>
                  {startDeinterleave.isPending ? 'Running…' : '▶ De-Interleave'}
                </button>
              </div>

              {/* FEC */}
              <div className="panel">
                <div className="panel-header"><span className="panel-title">FEC Decoder</span></div>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1rem', marginBottom: '1rem' }}>
                  <div className="form-group">
                    <label className="form-label">Scheme</label>
                    <select className="form-select" value={fecScheme} onChange={(e) => setFecScheme(e.target.value)}>
                      <option value="viterbi">Viterbi (convolutional)</option>
                      <option value="reed_solomon">Reed-Solomon</option>
                      <option value="ldpc">LDPC (stub)</option>
                    </select>
                  </div>
                </div>
                <button className="btn btn-secondary" onClick={runFEC} disabled={startFEC.isPending}>
                  {startFEC.isPending ? 'Decoding…' : '▶ Decode FEC'}
                </button>

                {/* FEC results */}
                {results?.find((r) => r.stage === 'fec')?.result_data && (() => {
                  const fecData = results.find((r) => r.stage === 'fec')!.result_data!;
                  return (
                    <div style={{ marginTop: '1rem', background: 'var(--bg-elevated)', borderRadius: 'var(--radius-md)', padding: '0.875rem', border: `1px solid ${fecData.decode_success ? 'rgba(57,255,136,0.25)' : 'rgba(255,92,92,0.25)'}` }}>
                      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                        {([
                          ['Scheme', String(fecData.scheme)],
                          ['BER', `${(Number(fecData.bit_error_rate) * 100).toFixed(2)}%`],
                          ['Corrections', String(fecData.corrections_made)],
                          ['Success', fecData.decode_success ? '✓ YES' : '✗ NO'],
                        ] as [string, string][]).map(([label, val]) => (
                          <div key={label} className="metric-block">
                            <span className="readout-label">{label}</span>
                            <span className="readout readout-sm" style={{ color: label === 'Success' ? (fecData.decode_success ? 'var(--accent-signal)' : 'var(--status-error)') : 'inherit' }}>
                              {val as string}
                            </span>
                          </div>
                        ))}
                      </div>
                      {!!fecData.notes && (
                        <div style={{ marginTop: '0.625rem', fontSize: '0.75rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                          {String(fecData.notes)}
                        </div>
                      )}
                    </div>
                  );
                })()}
              </div>
            </div>
          )}

          {/* ─ Bitstream ─ */}
          {activeTab === 'bitstream' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              {/* Correlate controls */}
              <div className="panel">
                <div className="panel-header"><span className="panel-title">Sync Word Correlation</span></div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.875rem' }}>
                  <div className="form-group">
                    <label className="form-label">Sync Word Library</label>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.375rem', maxHeight: 140, overflowY: 'auto', padding: '0.375rem', background: 'var(--bg-elevated)', borderRadius: 'var(--radius-md)', border: '1px solid var(--border)' }}>
                      {syncWords?.map((sw) => (
                        <label key={sw.id} style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', cursor: 'pointer', fontSize: '0.8rem' }}>
                          <input type="checkbox" checked={selectedSyncWords.includes(sw.id)}
                            onChange={(e) => setSelectedSyncWords(e.target.checked
                              ? [...selectedSyncWords, sw.id]
                              : selectedSyncWords.filter((id) => id !== sw.id)
                            )} />
                          <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--accent-signal)' }}>{sw.bit_pattern.slice(0, 16)}{sw.bit_pattern.length > 16 ? '…' : ''}</span>
                          <span style={{ color: 'var(--text-secondary)' }}>{sw.name}</span>
                        </label>
                      ))}
                    </div>
                  </div>
                  <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '0.75rem' }}>
                    <div className="form-group">
                      <label className="form-label">Custom Pattern</label>
                      <input className="form-input" value={customPattern} onChange={(e) => setCustomPattern(e.target.value)} placeholder="01111110..." style={{ fontFamily: 'var(--font-mono)' }} />
                    </div>
                    <div className="form-group">
                      <label className="form-label">Threshold</label>
                      <input className="form-input" type="number" value={corrThreshold} onChange={(e) => setCorrThreshold(e.target.value)} min="0" max="1" step="0.05" />
                    </div>
                  </div>
                  <button className="btn btn-secondary" onClick={runCorrelate} disabled={startCorrelate.isPending || (!selectedSyncWords.length && !customPattern)}>
                    {startCorrelate.isPending ? 'Correlating…' : '⟳ Run Correlation'}
                  </button>
                </div>
              </div>

              {/* Bitstream display */}
              <div className="panel">
                <div className="panel-header">
                  <span className="panel-title">Decoded Bitstream</span>
                  {corrResult && <span className="badge badge-signal">{(corrResult.result_data?.peaks as unknown[])?.length ?? 0} sync hits</span>}
                </div>
                <BitstreamView bits={demodBits} segments={corrSegments} />
              </div>
            </div>
          )}

          {/* ─ Export ─ */}
          {activeTab === 'export' && (
            <div className="panel">
              <div className="panel-header"><span className="panel-title">Export Results</span></div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.875rem' }}>
                {[
                  { label: 'JSON Report', desc: 'Full parameter report + results metadata', href: `/api/projects/${projectId}/export/json`, ext: 'json', icon: '{}' },
                  { label: 'PDF Report', desc: 'Formatted analysis summary document', href: `/api/projects/${projectId}/export/pdf`, ext: 'pdf', icon: '⎙' },
                  { label: 'Decoded Bitstream', desc: 'Raw decoded bits as plain text', href: `/api/projects/${projectId}/export/bits`, ext: 'txt', icon: '⋯' },
                ].map((item) => (
                  <a
                    key={item.ext}
                    href={item.href}
                    onClick={(e) => handleExport(e, item.href, item.ext)}
                    style={{ display: 'flex', alignItems: 'center', gap: '1rem', padding: '0.875rem', background: 'var(--bg-elevated)', border: '1px solid var(--border)', borderRadius: 'var(--radius-md)', color: 'var(--text-primary)', textDecoration: 'none', transition: 'border-color 0.15s' }}
                    onMouseEnter={(e) => (e.currentTarget.style.borderColor = 'var(--accent-signal)')}
                    onMouseLeave={(e) => (e.currentTarget.style.borderColor = 'var(--border)')}
                  >
                    <span style={{ width: 36, height: 36, borderRadius: 'var(--radius-md)', background: 'rgba(57,255,136,0.1)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '1rem', color: 'var(--accent-signal)', flexShrink: 0 }}>
                      {item.icon}
                    </span>
                    <div>
                      <div style={{ fontWeight: 600, fontSize: '0.875rem' }}>{item.label}</div>
                      <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>{item.desc}</div>
                    </div>
                    <span style={{ marginLeft: 'auto', fontSize: '0.75rem', color: 'var(--accent-signal)', fontFamily: 'var(--font-mono)' }}>↓ .{item.ext}</span>
                  </a>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* ── Right panel ── */}
        <div className="workspace-panel">
          <DetectedParamsPanel
            params={params ?? null}
            ml={mlResult && !mlResult.error ? mlResult : null}
            onModulationOverride={handleModulationOverride}
          />

          {/* Job progress */}
          {activeJobId && jobStatus === 'processing' && (
            <div className="panel">
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.625rem', marginBottom: '0.5rem' }}>
                <div className="spinner" style={{ width: 14, height: 14 }} />
                <span style={{ fontSize: '0.8rem', fontWeight: 500 }}>Processing…</span>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: 'var(--accent-signal)', marginLeft: 'auto' }}>{jobProgress}%</span>
              </div>
              <div className="progress-bar">
                <div className="progress-bar-fill" style={{ width: `${jobProgress}%` }} />
              </div>
            </div>
          )}

          {/* Previous results summary */}
          {results && results.length > 0 && (
            <div className="panel">
              <div className="panel-header"><span className="panel-title">Pipeline History</span></div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.375rem' }}>
                {results.map((r) => (
                  <div key={r.id} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0.375rem 0.5rem', background: 'var(--bg-elevated)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border)' }}>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: 'var(--accent-signal)', textTransform: 'uppercase' }}>{r.stage}</span>
                    <span style={{ fontSize: '0.65rem', color: 'var(--text-muted)' }}>
                      {new Date(r.created_at).toLocaleTimeString()}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
