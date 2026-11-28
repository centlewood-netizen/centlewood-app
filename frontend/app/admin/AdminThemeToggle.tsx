'use client';

import { useEffect, useState } from 'react';
import { useI18n } from '../../components/I18nProvider';

const labels = {
  fr: { light: 'Activer le mode clair', dark: 'Activer le mode sombre' },
  en: { light: 'Switch to light mode', dark: 'Switch to dark mode' },
  sw: { light: 'Washa mwonekano wa mwanga', dark: 'Washa mwonekano wa giza' },
  rn: { light: 'Gukoresha uburyo bw’umucyo', dark: 'Gukoresha uburyo bw’umwijima' },
} as const;

export function useAdminTheme() {
  const [isDark, setIsDark] = useState(false);

  useEffect(() => {
    setIsDark(window.localStorage.getItem('centlewood-admin-theme') === 'dark');
  }, []);

  function toggleTheme() {
    const nextIsDark = !isDark;
    window.localStorage.setItem('centlewood-admin-theme', nextIsDark ? 'dark' : 'light');
    setIsDark(nextIsDark);
  }

  return { isDark, toggleTheme };
}

export default function AdminThemeToggle({
  isDark,
  onToggle,
}: {
  isDark: boolean;
  onToggle: () => void;
}) {
  const { locale } = useI18n();
  const label = isDark ? labels[locale].light : labels[locale].dark;

  return (
    <button
      className="admin-theme-toggle"
      type="button"
      aria-label={label}
      aria-pressed={isDark}
      title={label}
      onClick={onToggle}
    >
      {isDark ? (
        <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <circle cx="12" cy="12" r="4" stroke="currentColor" strokeWidth="1.8" />
          <path d="M12 2v2m0 16v2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42M2 12h2m16 0h2M4.93 19.07l1.42-1.42m11.3-11.3 1.42-1.42" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
        </svg>
      ) : (
        <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path d="M20.2 15.1A8.4 8.4 0 0 1 8.9 3.8 8.5 8.5 0 1 0 20.2 15.1Z" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" />
        </svg>
      )}
    </button>
  );
}
