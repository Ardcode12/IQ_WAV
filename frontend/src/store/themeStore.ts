import { create } from 'zustand';

export type Theme = 'dark' | 'light';

const STORAGE_KEY = 'iqwave_theme';

const isTheme = (value: string | null): value is Theme => value === 'dark' || value === 'light';

export const getInitialTheme = (): Theme => {
  const saved = localStorage.getItem(STORAGE_KEY);
  return isTheme(saved) ? saved : 'dark';
};

export const applyTheme = (theme: Theme) => {
  document.documentElement.setAttribute('data-theme', theme);
  localStorage.setItem(STORAGE_KEY, theme);
};

interface ThemeState {
  theme: Theme;
  toggleTheme: () => void;
  setTheme: (theme: Theme) => void;
}

export const useThemeStore = create<ThemeState>((set, get) => ({
  theme: getInitialTheme(),
  toggleTheme: () => {
    const next: Theme = get().theme === 'dark' ? 'light' : 'dark';
    applyTheme(next);
    set({ theme: next });
  },
  setTheme: (theme) => {
    applyTheme(theme);
    set({ theme });
  },
}));

applyTheme(useThemeStore.getState().theme);
