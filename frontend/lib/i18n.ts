import en from '../messages/en.json';
import fr from '../messages/fr.json';
import rn from '../messages/rn.json';
import sw from '../messages/sw.json';

export const locales = ['fr', 'en', 'sw', 'rn'] as const;
export type Locale = (typeof locales)[number];
export type MessageKey = keyof typeof fr;

const dictionaries: Record<Locale, Record<MessageKey, string>> = {
  fr,
  en,
  sw,
  rn,
};

export const localeNames: Record<Locale, string> = {
  fr: 'Français',
  en: 'English',
  sw: 'Kiswahili',
  rn: 'Ikirundi',
};

export function isLocale(value: string | null | undefined): value is Locale {
  return locales.includes(value as Locale);
}

export function getDictionary(locale: Locale) {
  return dictionaries[locale];
}

export function localePath(path: string, locale: Locale): string {
  const cleanPath = path.startsWith('/') ? path : `/${path}`;
  const pathWithoutLocale = cleanPath.replace(/^\/(fr|en|sw|rn)(?=\/|$)/, '') || '/';
  return `/${locale}${pathWithoutLocale === '/' ? '' : pathWithoutLocale}`;
}
