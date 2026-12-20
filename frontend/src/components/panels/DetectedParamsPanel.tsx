import React from 'react';
import type { MlPrediction, ModulationCandidate } from '../../types';
import { ModulationProbabilityChart } from './ModulationProbabilityChart';

interface ConfidenceBarProps {
  value: number; // 0.0 – 1.0
  label?: string;
  showPercent?: boolean;
}

export const ConfidenceBar: React.FC<ConfidenceBarProps> = ({ value, label, showPercent = true }) => {
  const pct = Math.round(value * 100);
  const level = pct >= 75 ? 'high' : pct >= 45 ? 'medium' : 'low';
  const color = level === 'high' ? 'var(--accent-signal)' : level === 'medium' ? 'var(--status-warn)' : 'var(--status-error)';

  return (
    <div className="confidence-bar">
      {label && (
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>{label}</span>
          {showPercent && (
            <span style={{ fontSize: '0.7rem', fontFamily: 'var(--font-mono)', color }}>{pct}%</span>
          )}
        </div>
      )}
      <div className="confidence-bar-track">
        <div
          className={`confidence-bar-fill ${level}`}
          style={{ width: `${pct}%`, background: color }}
        />
      </div>
    </div>
  );
};

// ─── Detected Parameters Panel ────────────────────────────────────────────────

interface DetectedParamRowProps {
  label: string;
  value: string | null;
  confidence: number | null;
  unit?: string;
  candidates?: ModulationCandidate[];
  onOverride?: (val: string) => void;
  overrideOptions?: string[];
}

const DetectedParamRow: React.FC<DetectedParamRowProps> = ({
  label, value, confidence, unit, candidates, onOverride, overrideOptions,
}) => (
  <div style={{ marginBottom: '1rem' }}>
    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginBottom: '0.25rem' }}>
      <span style={{ fontSize: '0.7rem', fontWeight: 500, textTransform: 'uppercase', letterSpacing: '0.06em', color: 'var(--text-secondary)' }}>
        {label}
      </span>
      {value ? (
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.875rem', color: 'var(--accent-signal)' }}>
          {value}{unit ? ` ${unit}` : ''}
        </span>
      ) : (
        <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>—</span>
      )}
    </div>

    {confidence != null && (
      <ConfidenceBar value={confidence} />
    )}

    {candidates && candidates.length > 1 && (
      <div style={{ marginTop: '0.25rem', display: 'flex', gap: '0.25rem', flexWrap: 'wrap' }}>
        {candidates.slice(1, 4).map((c) => (
          <span key={c.name} style={{
            fontSize: '0.65rem',
            padding: '0.1rem 0.4rem',
            borderRadius: 999,
            background: 'var(--bg-elevated)',
            color: 'var(--text-muted)',
            border: '1px solid var(--border)',
            fontFamily: 'var(--font-mono)',
          }}>
            {c.name} {Math.round(c.confidence * 100)}%
          </span>
        ))}
      </div>
    )}

    {onOverride && overrideOptions && (
      <select
        className="form-select"
        style={{ marginTop: '0.375rem', fontSize: '0.75rem', padding: '0.3rem 0.5rem' }}
        defaultValue={value || ''}
        onChange={(e) => onOverride(e.target.value)}
      >
        <option value="" disabled>Override…</option>
        {overrideOptions.map((o) => (
          <option key={o} value={o}>{o}</option>
        ))}
      </select>
    )}
  </div>
);

// ─── Main panel ───────────────────────────────────────────────────────────────

interface DetectedParamsPanelProps {
  params: {
    sample_rate_estimate?: number | null;
    modulation_type?: string | null;
    modulation_confidence?: number | null;
    modulation_candidates?: string | null;
    fec_type?: string | null;
    fec_confidence?: number | null;
    interleaving_type?: string | null;
    interleaving_confidence?: number | null;
    snr_db?: number | null;
    signal_bandwidth?: number | null;
    symbol_rate?: number | null;
  } | null;
  ml?: MlPrediction | null;
  onModulationOverride?: (val: string) => void;
  onFECOverride?: (val: string) => void;
  onInterleavingOverride?: (val: string) => void;
}

const MODULATION_OPTIONS = ['BPSK', 'QPSK', '8PSK', 'CPFSK', 'GFSK', 'QAM16', 'QAM64', 'FSK2', 'FSK4'];
const FEC_OPTIONS = ['viterbi', 'reed_solomon', 'ldpc', 'none'];
const INTERLEAVING_OPTIONS = ['block', 'convolutional', 'diagonal', 'pseudo_random', 'none'];

const fmt = (n: number | null | undefined, decimals = 0, divisor = 1): string => {
  if (n == null) return '—';
  return (n / divisor).toLocaleString(undefined, { maximumFractionDigits: decimals });
};

export const DetectedParamsPanel: React.FC<DetectedParamsPanelProps> = ({
  params, ml, onModulationOverride, onFECOverride, onInterleavingOverride,
}) => {
  const mlOk = ml && !ml.error;
  const candidates: ModulationCandidate[] = params?.modulation_candidates
    ? (() => {
        try { return JSON.parse(params.modulation_candidates); }
        catch { return []; }
      })()
    : [];

  return (
    <div className="panel">
      <div className="panel-header">
        <span className="panel-title">Detected Parameters</span>
        {params && (
          <span className="badge badge-signal" style={{ fontSize: '0.6rem' }}>LIVE</span>
        )}
      </div>

      {!params ? (
        <div style={{ color: 'var(--text-muted)', fontSize: '0.8rem', textAlign: 'center', padding: '1.5rem 0' }}>
          Run analysis to detect parameters
        </div>
      ) : (
        <>
          {/* Signal metrics */}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem', marginBottom: '1rem', padding: '0.625rem', background: 'var(--bg-elevated)', borderRadius: 'var(--radius-md)', border: '1px solid var(--border)' }}>
            <div className="metric-block">
              <span className="readout-label">SNR</span>
              <span className="readout readout-sm">{fmt(params.snr_db, 1)} dB</span>
            </div>
            <div className="metric-block">
              <span className="readout-label">Bandwidth</span>
              <span className="readout readout-sm">{fmt(params.signal_bandwidth, 0, 1000)} kHz</span>
            </div>
            <div className="metric-block">
              <span className="readout-label">Sample Rate</span>
              <span className="readout readout-sm">{fmt(params.sample_rate_estimate, 0, 1000)} kS/s</span>
            </div>
            <div className="metric-block">
              <span className="readout-label">Symbol Rate</span>
              <span className="readout readout-sm">{fmt(params.symbol_rate, 0)} Bd</span>
            </div>
          </div>

          <DetectedParamRow
            label="Modulation"
            value={params.modulation_type ?? null}
            confidence={params.modulation_confidence ?? null}
            candidates={mlOk ? undefined : candidates}
            onOverride={onModulationOverride}
            overrideOptions={MODULATION_OPTIONS}
          />

          {/* V3 ML classifier breakdown */}
          {mlOk && (
            <div style={{
              marginTop: '-0.25rem',
              marginBottom: '1rem',
              padding: '0.625rem',
              background: 'var(--bg-elevated)',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border)',
            }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
                <span style={{ fontSize: '0.65rem', fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.06em', color: 'var(--text-secondary)' }}>
                  Class Probabilities
                </span>
                <span
                  className={`badge badge-${ml!.confidence_level === 'high' ? 'signal' : ml!.confidence_level === 'medium' ? 'warn' : 'error'}`}
                  style={{ fontSize: '0.55rem' }}
                >
                  {ml!.confidence_level} confidence
                </span>
              </div>

              <ModulationProbabilityChart
                probabilities={ml!.probabilities}
                predictedClass={ml!.predicted_class}
              />

              <div style={{
                marginTop: '0.5rem',
                paddingTop: '0.4rem',
                borderTop: '1px solid var(--border)',
                display: 'flex',
                justifyContent: 'space-between',
                fontFamily: 'var(--font-mono)',
                fontSize: '0.62rem',
                color: 'var(--text-muted)',
              }}>
              
              </div>
              
            </div>
          )}

          <DetectedParamRow
            label="FEC Scheme"
            value={params.fec_type ?? null}
            confidence={params.fec_confidence ?? null}
            onOverride={onFECOverride}
            overrideOptions={FEC_OPTIONS}
          />

          <DetectedParamRow
            label="Interleaving"
            value={params.interleaving_type ?? null}
            confidence={params.interleaving_confidence ?? null}
            onOverride={onInterleavingOverride}
            overrideOptions={INTERLEAVING_OPTIONS}
          />
        </>
      )}
    </div>
  );
};
