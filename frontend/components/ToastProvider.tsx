'use client';

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react';
import { useI18n } from './I18nProvider';
import type { MessageKey } from '../lib/i18n';

type ToastMessage = {
  id: number;
  message: string;
};

type ApiErrorDetail = {
  status: number;
  message: string;
  sessionExpired?: boolean;
  messageKey?: MessageKey;
};

type ToastContextValue = {
  notify: (message: string) => void;
};

const ToastContext = createContext<ToastContextValue | null>(null);

export function ToastProvider({ children }: { children: ReactNode }) {
  const { t } = useI18n();
  const [toast, setToast] = useState<ToastMessage | null>(null);

  const notify = useCallback((message: string) => {
    setToast({ id: Date.now(), message });
  }, []);

  useEffect(() => {
    function handleApiError(event: Event) {
      const detail = (event as CustomEvent<ApiErrorDetail>).detail;
      if (!detail) return;

      if (detail.sessionExpired) {
        notify(t('sessionExpired'));
      } else if (detail.status === 401) {
        notify(detail.message || t('requestError'));
      } else if (detail.status === 403) {
        notify(detail.message || t('forbidden'));
      } else {
        notify(detail.messageKey ? t(detail.messageKey) : detail.message || t('requestError'));
      }
    }

    window.addEventListener('centlewood:api-error', handleApiError);
    return () => window.removeEventListener('centlewood:api-error', handleApiError);
  }, [notify, t]);

  useEffect(() => {
    if (!toast) return;
    const timeout = window.setTimeout(() => setToast(null), 6000);
    return () => window.clearTimeout(timeout);
  }, [toast]);

  return (
    <ToastContext.Provider value={{ notify }}>
      {children}
      {toast && (
        <div className="toast-banner" role="alert">
          <span>{toast.message}</span>
          <button type="button" onClick={() => setToast(null)} aria-label={t('close')}>
            ×
          </button>
        </div>
      )}
    </ToastContext.Provider>
  );
}

export function useToast() {
  const context = useContext(ToastContext);
  if (!context) {
    throw new Error('useToast doit être utilisé dans ToastProvider.');
  }
  return context.notify;
}
