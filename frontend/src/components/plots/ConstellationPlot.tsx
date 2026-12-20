import React, { useEffect, useRef } from 'react';
import type { ConstellationPoint } from '../../types';
import { useThemeStore } from '../../store/themeStore';
import { getPlotTheme } from '../../theme/plotTheme';

interface ConstellationPlotProps {
  points: ConstellationPoint[];
  modulation?: string;
  height?: number;
}

// Reference constellation points for overlay
const REF_CONSTELLATIONS: Record<string, { i: number; q: number }[]> = {
  BPSK:  [{ i: 1, q: 0 }, { i: -1, q: 0 }],
  QPSK:  [
    { i:  0.707, q:  0.707 }, { i: -0.707, q:  0.707 },
    { i: -0.707, q: -0.707 }, { i:  0.707, q: -0.707 },
  ],
  '8PSK': Array.from({ length: 8 }, (_, k) => ({
    i: Math.cos((2 * Math.PI * k) / 8),
    q: Math.sin((2 * Math.PI * k) / 8),
  })),
};

export const ConstellationPlot: React.FC<ConstellationPlotProps> = ({
  points, modulation, height = 320,
}) => {
  const ref = useRef<HTMLDivElement>(null);
  const theme = useThemeStore((s) => s.theme);

  useEffect(() => {
    if (!ref.current || !points.length) return;
    const pt = getPlotTheme(theme);

    const load = async () => {
      const PlotlyModule = await import('plotly.js-dist-min');
      const Plotly = (PlotlyModule as any).default ?? PlotlyModule;

      const traces: Plotly.Data[] = [
        // Scatter of IQ points
        {
          type: 'scatter' as const,
          mode: 'markers' as const,
          x: points.map((p) => p.i),
          y: points.map((p) => p.q),
          marker: {
            color: pt.data,
            size: 3,
            opacity: 0.6,
            line: { width: 0 },
          },
          name: 'Received',
          hovertemplate: 'I: %{x:.3f}<br>Q: %{y:.3f}<extra></extra>',
        },
      ];

      // Overlay reference constellation if known
      const refPts = modulation ? REF_CONSTELLATIONS[modulation] : null;
      if (refPts) {
        traces.push({
          type: 'scatter' as const,
          mode: 'markers' as const,
          x: refPts.map((p) => p.i),
          y: refPts.map((p) => p.q),
          marker: { color: pt.signal, size: 10, symbol: 'cross', line: { width: 2, color: pt.signal } },
          name: 'Ideal',
        });
      }

      // Unit circle for PSK
      if (modulation?.includes('PSK') || modulation?.includes('FSK')) {
        const theta = Array.from({ length: 361 }, (_, i) => (i * Math.PI) / 180);
        traces.push({
          type: 'scatter' as const,
          mode: 'lines' as const,
          x: theta.map(Math.cos),
          y: theta.map(Math.sin),
          line: { color: pt.unitCircle, width: 1, dash: 'dot' },
          showlegend: false,
          hoverinfo: 'skip' as const,
        });
      }

      const layout: Partial<Plotly.Layout> = {
        paper_bgcolor: pt.paper,
        plot_bgcolor: pt.plot,
        margin: { t: 10, b: 40, l: 50, r: 20 },
        height,
        xaxis: {
          title: { text: 'In-Phase (I)', font: { color: pt.axis, size: 11 } },
          color: pt.axis,
          gridcolor: pt.grid,
          zerolinecolor: pt.zeroline,
          zeroline: true,
          tickfont: { family: 'JetBrains Mono', size: 10, color: pt.axis },
          scaleanchor: 'y',
        },
        yaxis: {
          title: { text: 'Quadrature (Q)', font: { color: pt.axis, size: 11 } },
          color: pt.axis,
          gridcolor: pt.grid,
          zerolinecolor: pt.zeroline,
          zeroline: true,
          tickfont: { family: 'JetBrains Mono', size: 10, color: pt.axis },
        },
        legend: {
          font: { color: pt.axis, size: 10 },
          bgcolor: 'transparent',
        },
        font: { family: 'Poppins, sans-serif' },
      };

      await Plotly.react(ref.current!, traces, layout, {
        responsive: true,
        displaylogo: false,
      });
    };

    load().catch(console.error);
  }, [points, modulation, height, theme]);

  if (!points.length) {
    return (
      <div style={{ height, display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-muted)', fontSize: '0.8rem' }}>
        No constellation data — run demodulation first
      </div>
    );
  }

  return <div ref={ref} style={{ width: '100%', minHeight: height }} />;
};
