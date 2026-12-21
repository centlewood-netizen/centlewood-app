'use client';

import Link from 'next/link';
import { useEffect, useMemo, useState } from 'react';
import { useI18n } from '../../components/I18nProvider';
import { apiRequest } from '../../lib/api';
import { localePath } from '../../lib/i18n';
import styles from './publication.module.css';

type PublishModel = {
  name: string;
  app_label: string;
  model_name: string;
  can_add: boolean;
  can_change: boolean;
  can_view: boolean;
};

type PublishingDashboard = {
  apps: {
    name: string;
    app_label: string;
    models: PublishModel[];
  }[];
};

type PublishAction = {
  key: string;
  label: string;
  href: string;
};

const words = {
  fr: {
    title: 'Espace de publication',
    description: 'Consultez le catalogue comme les autres utilisateurs. Vous ne pouvez gérer que les contenus que vous avez ajoutés, selon les autorisations de votre groupe.',
    publish: 'Publier',
    myContent: 'Mes contenus',
    loading: 'Chargement des autorisations…',
    error: 'Impossible de charger vos autorisations de publication.',
    none: 'Aucune action de publication ne vous est actuellement autorisée.',
  },
  en: {
    title: 'Publishing',
    description: 'Browse the catalogue like other users. You can only manage content you added, within your group permissions.',
    publish: 'Publish',
    myContent: 'My content',
    loading: 'Loading permissions…',
    error: 'Could not load your publishing permissions.',
    none: 'You do not currently have any publishing actions.',
  },
  sw: {
    title: 'Uchapishaji',
    description: 'Tazama katalogi kama watumiaji wengine. Unaweza kusimamia maudhui uliyoongeza tu, kulingana na ruhusa za kikundi chako.',
    publish: 'Chapisha',
    myContent: 'Maudhui yangu',
    loading: 'Inapakia ruhusa…',
    error: 'Imeshindikana kupakia ruhusa zako za uchapishaji.',
    none: 'Kwa sasa huna ruhusa ya kuchapisha.',
  },
  rn: {
    title: 'Gusohora ibirimwo',
    description: 'Raba ibirimwo nk’abandi bakoresha. Ushobora gucungera gusa ivyo washizeko, ukurikije uburenganzira bw’umugwi wawe.',
    publish: 'Sohora',
    myContent: 'Ibirimwo vyanje',
    loading: 'Turiko turaraba uburenganzira…',
    error: 'Ntivyashobotse kuraba uburenganzira bwawe bwo gusohora.',
    none: 'Nta gikorwa co gusohora wemerewe ubu.',
  },
} as const;

export default function PublicationPage() {
  const { locale } = useI18n();
  const t = words[locale];
  const [dashboard, setDashboard] = useState<PublishingDashboard | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    apiRequest<PublishingDashboard>('admin/dashboard/')
      .then((result) => {
        if (active) setDashboard(result);
      })
      .catch(() => {
        if (active) setError(t.error);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [t.error]);

  const actions = useMemo(() => dashboard?.apps.flatMap((app) =>
    app.models.flatMap((model) => {
      const entries: PublishAction[] = [];
      if (model.can_add) {
        entries.push({
          key: `${model.app_label}-${model.model_name}-add`,
          label: `${t.publish} : ${model.name}`,
          href: localePath(
            `/admin/${model.app_label}/${model.model_name}/add/`,
            locale,
          ),
        });
      }
      if (model.can_view || model.can_change) {
        entries.push({
          key: `${model.app_label}-${model.model_name}-own`,
          label: `${t.myContent} : ${model.name}`,
          href: localePath(
            `/admin/${model.app_label}/${model.model_name}/`,
            locale,
          ),
        });
      }
      return entries;
    }),
  ) ?? [], [dashboard, locale, t.myContent, t.publish]);

  return (
    <main className="screen">
      <section className={`catalog-layout ${styles.page}`}>
        <header className={styles.heading}>
          <p className="eyebrow">{t.title}</p>
          <h1>{t.title}</h1>
          <p className="lede">{t.description}</p>
        </header>
        {loading && <p role="status">{t.loading}</p>}
        {error && <p className={styles.error} role="alert">{error}</p>}
        {!loading && !error && (
          <div className={styles.actions}>
            {actions.map((action) => (
              <Link className={styles.action} href={action.href} key={action.key}>
                {action.label}
                <span aria-hidden="true">→</span>
              </Link>
            ))}
            {actions.length === 0 && <p role="status">{t.none}</p>}
          </div>
        )}
      </section>
    </main>
  );
}
