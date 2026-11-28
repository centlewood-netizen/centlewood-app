'use client';

import { localeNames, locales, type Locale } from '../lib/i18n';
import { useI18n } from './I18nProvider';

export default function LocaleSwitcher({ className = 'locale-select-label' }: { className?: string }) {
  const { locale, t } = useI18n();

  function changeLocale(nextLocale: Locale) {
    const currentPath = window.location.pathname;
    const pathWithoutLocale =
      currentPath.replace(/^\/(fr|en|sw|rn)(?=\/|$)/, '') || '/';
    document.cookie = `NEXT_LOCALE=${nextLocale}; Path=/; Max-Age=31536000; SameSite=Lax`;
    window.location.assign(
      `/${nextLocale}${pathWithoutLocale}${window.location.search}${window.location.hash}`,
    );
  }

  return (
    <label className={className}>
      <span className="sr-only">{t('language')}</span>
      <select
        aria-label={t('language')}
        value={locale}
        onChange={(event) => changeLocale(event.target.value as Locale)}
      >
        {locales.map((item) => (
          <option value={item} key={item}>{localeNames[item]}</option>
        ))}
      </select>
    </label>
  );
}
