import { headers } from 'next/headers';
import { isLocale, type Locale } from './i18n';

export async function getRequestLocale(): Promise<Locale> {
  const requestHeaders = await headers();
  const locale = requestHeaders.get('x-centlewood-locale');
  return isLocale(locale) ? locale : 'fr';
}
