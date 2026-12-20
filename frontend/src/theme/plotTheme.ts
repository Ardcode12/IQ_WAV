import type { Theme } from '../store/themeStore';

export interface PlotTheme {
  paper: string;
  plot: string;
  grid: string;
  zeroline: string;
  unitCircle: string;
  axis: string;
  annotationBg: string;
  signal: string;
  signalFill: string;
  data: string;
  warn: string;
  waterfallColorscale: [number, string][];
}

const DARK: PlotTheme = {
  paper: 'transparent',
  plot: '#080A0F',
  grid: '#1C2333',
  zeroline: '#232938',
  unitCircle: '#232938',
  axis: '#8B93A7',
  annotationBg: 'rgba(11,14,20,0.85)',
  signal: '#39FF88',
  signalFill: 'rgba(57,255,136,0.06)',
  data: '#3DD9FF',
  warn: '#FFB020',
  waterfallColorscale: [
    [0.0,  '#000000'],
    [0.15, '#001a0d'],
    [0.35, '#003320'],
    [0.55, '#006644'],
    [0.72, '#39FF88'],
    [0.88, '#3DD9FF'],
    [1.0,  '#ffffff'],
  ],
};

const LIGHT: PlotTheme = {
  paper: 'transparent',
  plot: '#FFFFFF',
  grid: '#E6EBF2',
  zeroline: '#C3CDDA',
  unitCircle: '#C3CDDA',
  axis: '#5A6473',
  annotationBg: 'rgba(255,255,255,0.92)',
  signal: '#0E9F5A',
  signalFill: 'rgba(14,159,90,0.08)',
  data: '#0E86D4',
  warn: '#B7791F',
  waterfallColorscale: [
    [0.0,  '#EEF3F8'],
    [0.2,  '#C7E3D3'],
    [0.45, '#6FC49A'],
    [0.65, '#1FA867'],
    [0.82, '#0E86D4'],
    [1.0,  '#0A2A3A'],
  ],
};

export const getPlotTheme = (theme: Theme): PlotTheme => (theme === 'light' ? LIGHT : DARK);
