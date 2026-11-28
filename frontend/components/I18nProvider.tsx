'use client';

import { createContext, useCallback, useContext, useMemo, type ReactNode } from 'react';
import type { Locale, MessageKey } from '../lib/i18n';

type I18nContextValue = {
  locale: Locale;
  t: (key: MessageKey) => string;
};

const I18nContext = createContext<I18nContextValue | null>(null);

export function I18nProvider({
  locale: serverLocale,
  messages,
  children,
}: {
  locale: Locale;
  messages: Record<MessageKey, string>;
  children: ReactNode;
}) {
  const t = useCallback((key: MessageKey) => messages[key], [messages]);
  const value = useMemo(() => ({ locale: serverLocale, t }), [serverLocale, t]);
  return (
    <I18nContext.Provider value={value}>
      {children}
    </I18nContext.Provider>
  );
}

export function useI18n() {
  const context = useContext(I18nContext);
  if (!context) {
    throw new Error('useI18n doit être utilisé dans I18nProvider.');
  }
  return context;
}
