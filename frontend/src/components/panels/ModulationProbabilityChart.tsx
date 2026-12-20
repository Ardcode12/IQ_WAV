import React from 'react';

const CLASS_ORDER = ['BPSK', 'QPSK', '8PSK', 'CPFSK', 'GFSK', 'QAM16', 'QAM64'];

interface ModulationProbabilityChartProps {
  probabilities: Record<string, number>;
  predictedClass?: string;
  compact?: boolean;
}

/**
 * Per-class probability distribution from the V3 classifier.
 * CSS bars (theme-aware) — no chart library needed for a 7-class breakdown.
 */
export const ModulationProbabilityChart: React.FC<ModulationProbabilityChartProps> = ({
  probabilities, predictedClass, compact = false,
}) => {
  const names = [
    ...CLASS_ORDER.filter((c) => c in probabilities),
    ...Object.keys(probabilities).filter((c) => !CLASS_ORDER.includes(c)),
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: compact ? 3 : 5 }}>
      {names.map((name) => {
        const pct = (probabilities[name] ?? 0) * 100;
        const isTop = name === predictedClass;
        return (
          <div
            key={name}
            style={{ display: 'grid', gridTemplateColumns: '52px 1fr 46px', alignItems: 'center', gap: 6 }}
          >
            <span style={{
              fontFamily: 'var(--font-mono)',
              fontSize: '0.7rem',
              fontWeight: isTop ? 600 : 400,
              color: isTop ? 'var(--accent-signal)' : 'var(--text-secondary)',
            }}>
              {name}
            </span>
            <div className="confidence-bar-track" style={{ height: compact ? 4 : 6 }}>
              <div style={{
                width: `${Math.max(pct, 0.75)}%`,
                height: '100%',
                borderRadius: 999,
                background: isTop ? 'var(--accent-signal)' : 'var(--accent-data)',
                opacity: isTop ? 1 : 0.5,
                transition: 'width 0.4s ease',
              }} />
            </div>
            <span style={{
              fontFamily: 'var(--font-mono)',
              fontSize: '0.7rem',
              textAlign: 'right',
              color: isTop ? 'var(--accent-signal)' : 'var(--text-muted)',
            }}>
              {pct.toFixed(1)}%
            </span>
          </div>
        );
      })}
    </div>
  );
};
