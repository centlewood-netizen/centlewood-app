'use client';

import { useI18n } from './I18nProvider';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useEffect, useState } from 'react';
import { hasAuthTokens } from '../lib/api';
import { localePath, type MessageKey } from '../lib/i18n';
import LocaleSwitcher from './LocaleSwitcher';

const socialLinks = [
  {
    name: 'X',
    href: 'https://x.com/centlewood28292',
    path: 'M18.9 2H22l-6.8 7.8L23.2 22h-6.3L12 14.6 5.6 22H2.4l7.3-8.4L1.8 2h6.5l4.5 6.7L18.9 2Zm-1.1 18h1.7L7.3 3.9H5.5L17.8 20Z',
  },
  {
    name: 'Facebook',
    href: 'https://www.facebook.com/profile.php?id=61580016760435',
    path: 'M13.5 21v-8h2.7l.4-3.1h-3.1v-2c0-.9.3-1.5 1.6-1.5h1.7V3.6c-.3 0-1.3-.1-2.5-.1-2.5 0-4.2 1.5-4.2 4.3v2.1H7.3V13h2.8v8h3.4Z',
  },
  {
    name: 'Instagram',
    href: 'https://www.instagram.com/centlewood2026/',
    path: 'M7 2h10a5 5 0 0 1 5 5v10a5 5 0 0 1-5 5H7a5 5 0 0 1-5-5V7a5 5 0 0 1 5-5Zm0 2.2A2.8 2.8 0 0 0 4.2 7v10A2.8 2.8 0 0 0 7 19.8h10a2.8 2.8 0 0 0 2.8-2.8V7A2.8 2.8 0 0 0 17 4.2H7Zm5 3a4.8 4.8 0 1 1 0 9.6 4.8 4.8 0 0 1 0-9.6Zm0 2.2a2.6 2.6 0 1 0 0 5.2 2.6 2.6 0 0 0 0-5.2Zm5.1-3.5a1.2 1.2 0 1 1 0 2.4 1.2 1.2 0 0 1 0-2.4Z',
  },
  {
    name: 'TikTok',
    href: 'https://www.tiktok.com/@centlewood',
    path: 'M19.6 6.2a5.8 5.8 0 0 1-3.5-1.2v8.2a6.1 6.1 0 1 1-5.3-6.1v3.2a2.9 2.9 0 1 0 2.1 2.8V2h3.2c.2 2 1.6 3.6 3.5 4v.2Z',
  },
  {
    name: 'YouTube',
    href: 'https://www.youtube.com/@Centlewood',
    path: 'M23.5 6.2a3 3 0 0 0-2.1-2.1C19.5 3.6 12 3.6 12 3.6s-7.5 0-9.4.5A3 3 0 0 0 .5 6.2 31 31 0 0 0 0 12a31 31 0 0 0 .5 5.8 3 3 0 0 0 2.1 2.1c1.9.5 9.4.5 9.4.5s7.5 0 9.4-.5a3 3 0 0 0 2.1-2.1A31 31 0 0 0 24 12a31 31 0 0 0-.5-5.8ZM9.6 15.6V8.4l6.3 3.6-6.3 3.6Z',
  },
  {
    name: 'LinkedIn',
    href: 'https://www.linkedin.com/in/centlewood-undefined-3b80a0450/',
    path: 'M5.2 7.2a2 2 0 1 0 0-4 2 2 0 0 0 0 4ZM3.5 9h3.4v11H3.5V9Zm5.5 0h3.3v1.5h.1A3.6 3.6 0 0 1 15.7 8c3.5 0 4.2 2.3 4.2 5.3V20h-3.4v-5.9c0-1.4 0-3.2-2-3.2s-2.3 1.5-2.3 3.1V20H9V9Z',
  },
] as const;

export default function SiteFooter({ tagline = 'streaming' }: { tagline?: MessageKey }) {
  const { locale, t } = useI18n();
  const pathname = usePathname();
  const [authenticated, setAuthenticated] = useState(false);

  useEffect(() => {
    setAuthenticated(hasAuthTokens());
  }, [pathname]);

  return (
    <footer className="site-footer">
      <div className="site-footer-inner">
        <Link className="site-footer-brand" href={localePath('/', locale)}>CENTLEWOOD</Link>
        <nav className="site-footer-socials" aria-label="Réseaux sociaux de CENTLEWOOD">
          {socialLinks.map((social) => (
            <a
              href={social.href}
              key={social.name}
              target="_blank"
              rel="noopener noreferrer"
              aria-label={`CENTLEWOOD sur ${social.name}`}
              title={social.name}
            >
              <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
                <path d={social.path} />
              </svg>
            </a>
          ))}
        </nav>
        <nav className="site-footer-info-links" aria-label={t('footerInfoNavigation')}>
          <Link href={localePath('/pages/confidentialite', locale)}>{t('footerPrivacy')}</Link>
          <Link href={localePath('/pages/help', locale)}>{t('footerHelp')}</Link>
          <Link href={localePath(authenticated ? '/profile' : '/login', locale)}>{t('footerAccount')}</Link>
          <Link href={localePath('/pages/conditions', locale)}>{t('footerTerms')}</Link>
          <Link href={localePath('/pages/contact', locale)}>{t('footerContact')}</Link>
        </nav>
        <div className="site-footer-controls">
          <span>{t(tagline)}</span>
          <LocaleSwitcher />
          <a className="site-footer-back-to-top" href="#top" aria-label="Retour en haut">↑</a>
        </div>
      </div>
    </footer>
  );
}
