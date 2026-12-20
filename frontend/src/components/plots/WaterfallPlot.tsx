import React, { useEffect, useRef } from 'react';
import { useThemeStore } from '../../store/themeStore';
import { getPlotTheme } from '../../theme/plotTheme';

interface WaterfallPlotProps {
  freqs: number[];
  times: number[];
  matrix: number[][];  // [time][freq] in dBm
  height?: number;
}

export const WaterfallPlot: React.FC<WaterfallPlotProps> = ({
  freqs, times, matrix, height = 320,
}) => {
  const ref = useRef<HTMLDivElement>(null);
  const plotRef = useRef<boolean>(false);
  const theme = useThemeStore((s) => s.theme);

  useEffect(() => {
    if (!ref.current || !matrix.length) return;
    const pt = getPlotTheme(theme);

    const load = async () => {
      const PlotlyModule = await import('plotly.js-dist-min');
      const Plotly = (PlotlyModule as any).default ?? PlotlyModule;

      const trace = {
        type: 'heatmap' as const,
        z: matrix,
        x: freqs,
        y: times,
        colorscale: pt.waterfallColorscale,
        showscale: true,
        colorbar: {
          thickness: 10,
          tickfont: { family: 'JetBrains Mono', size: 10, color: pt.axis },
          ticksuffix: ' dBm',
          title: { text: 'Power', font: { color: pt.axis, size: 10 } },
        },
        hoverongaps: false,
      };

      const layout = {
        paper_bgcolor: pt.paper,
        plot_bgcolor: pt.plot,
        margin: { t: 10, b: 40, l: 60, r: 60 },
        height,
        xaxis: {
          title: { text: 'Frequency (Hz)', font: { color: pt.axis, size: 11 } },
          color: pt.axis,
          gridcolor: pt.grid,
          zerolinecolor: pt.zeroline,
          tickfont: { family: 'JetBrains Mono', size: 10, color: pt.axis },
        },
        yaxis: {
          title: { text: 'Time (s)', font: { color: pt.axis, size: 11 } },
          color: pt.axis,
          gridcolor: pt.grid,
          tickfont: { family: 'JetBrains Mono', size: 10, color: pt.axis },
        },
        font: { family: 'Poppins, sans-serif' },
      };

      const config: Partial<Plotly.Config> = {
        responsive: true,
        displaylogo: false,
        toImageButtonOptions: { format: 'png' as const, filename: 'iqwave_waterfall' },
      };

      if (!plotRef.current) {
        await Plotly.newPlot(ref.current!, [trace], layout, config);
        plotRef.current = true;
      } else {
        await Plotly.react(ref.current!, [trace], layout, config);
      }
    };

    load().catch(console.error);
  }, [freqs, times, matrix, height, theme]);

  return <div ref={ref} style={{ width: '100%', minHeight: height }} />;
};
