/* From Uiverse.io by ArturCodeCraft - https://uiverse.io/ArturCodeCraft/big-chipmunk-22
MIT License, Copyright (c) ArturCodeCraft (Artur) */
import { useEffect, useState } from 'react';
import './theme-toggle.css';

const THEME_KEY = 'kbc-theme';

export function initialiseTheme() {
  try {
    document.documentElement.dataset.theme = localStorage.getItem(THEME_KEY) === 'dark' ? 'dark' : 'light';
  } catch {
    document.documentElement.dataset.theme = 'light';
  }
}

export default function ThemeToggle() {
  const [dark, setDark] = useState(() => document.documentElement.dataset.theme === 'dark');

  useEffect(() => {
    const sync = (event: StorageEvent) => {
      if (event.key === THEME_KEY) {
        const next = event.newValue === 'dark';
        document.documentElement.dataset.theme = next ? 'dark' : 'light';
        setDark(next);
      }
    };
    window.addEventListener('storage', sync);
    return () => window.removeEventListener('storage', sync);
  }, []);

  const toggle = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.dataset.theme = next ? 'dark' : 'light';
    try { localStorage.setItem(THEME_KEY, next ? 'dark' : 'light'); } catch { /* Storage can be unavailable. */ }
  };

  return (
    <div className="kbc-theme-toggle-wrap">
      <div className="kbc-theme-toggle-background">
        <button type="button" className="kbc-theme-toggle" onClick={toggle} aria-label={dark ? 'Switch to light mode' : 'Switch to dark mode'} aria-pressed={dark}>
          <span className="kbc-theme-toggle-orb" />
          <span className="kbc-theme-toggle-rays" aria-hidden="true">
            {Array.from({ length: 8 }, (_, index) => <span key={index} />)}
          </span>
        </button>
      </div>
    </div>
  );
}
