import React, { useEffect, useRef } from 'react';
import { useThemeStore } from '../../store/themeStore';
import { getPlotTheme } from '../../theme/plotTheme';

interface PSDPlotProps {
  freqs: number[];
  powers: number[];
  height?: number;
  centerFreq?: number;
}

export const PSDPlot: React.FC<PSDPlotProps> = ({ freqs, powers, height = 200, centerFreq }) => {
  const ref = useRef<HTMLDivElement>(null);
  const theme = useThemeStore((s) => s.theme);

  useEffect(() => {
    if (!ref.current || !freqs.length) return;
    const pt = getPlotTheme(theme);

    const load = async () => {
      const PlotlyModule = await import('plotly.js-dist-min');
      const Plotly = (PlotlyModule as any).default ?? PlotlyModule;

      // Find noise floor for annotation
      const noiseFloor = powers.slice().sort((a, b) => a - b)[Math.floor(powers.length * 0.15)];
      const peakPower = Math.max(...powers);
      const peakFreq = freqs[powers.indexOf(peakPower)];

      const traces: Plotly.Data[] = [
        {
          type: 'scatter' as const,
          mode: 'lines' as const,
          x: freqs,
          y: powers,
          line: { color: pt.signal, width: 1.5 },
          fill: 'tozeroy' as const,
          fillcolor: pt.signalFill,
          name: 'PSD',
          hovertemplate: '%{x:.1f} Hz<br>%{y:.1f} dBm<extra></extra>',
        },
        // Noise floor line
        {
          type: 'scatter' as const,
          mode: 'lines' as const,
          x: [freqs[0], freqs[freqs.length - 1]],
          y: [noiseFloor, noiseFloor],
          line: { color: pt.warn, width: 1, dash: 'dot' },
          name: 'Noise floor',
          hoverinfo: 'skip' as const,
        },
      ];

      const annotations: Partial<Plotly.Annotation>[] = [
        {
          x: peakFreq,
          y: peakPower,
          text: `Peak<br>${peakPower.toFixed(1)} dBm`,
          showarrow: true,
          arrowcolor: pt.signal,
          arrowhead: 2,
          arrowsize: 0.8,
          ax: 0,
          ay: -28,
          font: { color: pt.signal, size: 10, family: 'JetBrains Mono' },
          bgcolor: pt.annotationBg,
          bordercolor: pt.signal,
          borderwidth: 1,
        },
      ];

      if (centerFreq) {
        traces.push({
          type: 'scatter' as const,
          mode: 'lines' as const,
          x: [centerFreq, centerFreq],
          y: [noiseFloor - 5, peakPower + 3],
          line: { color: pt.data, width: 1, dash: 'dash' },
          name: 'Center freq',
          hoverinfo: 'skip' as const,
        });
      }

      const layout: Partial<Plotly.Layout> = {
        paper_bgcolor: pt.paper,
        plot_bgcolor: pt.plot,
        margin: { t: 10, b: 40, l: 60, r: 20 },
        height,
        xaxis: {
          title: { text: 'Frequency (Hz)', font: { color: pt.axis, size: 11 } },
          color: pt.axis,
          gridcolor: pt.grid,
          zerolinecolor: pt.zeroline,
          tickfont: { family: 'JetBrains Mono', size: 10, color: pt.axis },
        },
        yaxis: {
          title: { text: 'Power (dBm)', font: { color: pt.axis, size: 11 } },
          color: pt.axis,
          gridcolor: pt.grid,
          tickfont: { family: 'JetBrains Mono', size: 10, color: pt.axis },
        },
        legend: { font: { color: pt.axis, size: 10 }, bgcolor: 'transparent' },
        annotations,
        font: { family: 'Poppins, sans-serif' },
      };

      await Plotly.react(ref.current!, traces, layout, {
        responsive: true,
        displaylogo: false,
      });
    };

    load().catch(console.error);
  }, [freqs, powers, height, centerFreq, theme]);

  return <div ref={ref} style={{ width: '100%', minHeight: height }} />;
};
