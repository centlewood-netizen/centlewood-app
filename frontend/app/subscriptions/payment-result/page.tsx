'use client';

import Link from 'next/link';
import { useEffect, useState } from 'react';
import { useI18n } from '../../../components/I18nProvider';
import { apiRequest } from '../../../lib/api';
import { localePath } from '../../../lib/i18n';
import styles from '../subscriptions.module.css';

type ResultState = 'checking' | 'success' | 'error';

export default function SubscriptionPaymentResultPage() {
  const { locale } = useI18n();
  const [state, setState] = useState<ResultState>('checking');
  const [message, setMessage] = useState('Vérification du paiement auprès de Flutterwave…');

  useEffect(() => {
    let cancelled = false;
    const params = new URLSearchParams(window.location.search);
    const status = params.get('status');
    const txRef = params.get('tx_ref');
    const transactionId = params.get('transaction_id');

    if (status !== 'successful' || !txRef || !transactionId) {
      setState('error');
      setMessage('Le paiement n’a pas abouti ou a été annulé. Aucun abonnement n’a été activé.');
      return () => { cancelled = true; };
    }

    apiRequest<{ paid: boolean; plan_type: string }>('payments/flutterwave/verify/', {
      method: 'POST',
      body: JSON.stringify({ tx_ref: txRef, transaction_id: transactionId }),
    }).then((result) => {
      if (cancelled) return;
      setState('success');
      setMessage(`Paiement confirmé. Votre abonnement ${result.plan_type} est maintenant actif.`);
    }).catch((error: unknown) => {
      if (cancelled) return;
      setState('error');
      setMessage(error instanceof Error ? error.message : 'La vérification du paiement a échoué.');
    });

    return () => { cancelled = true; };
  }, []);

  return (
    <main className={styles.page}>
      <section className={styles.resultCard} aria-live="polite">
        <p className={state === 'success' ? styles.resultSuccess : state === 'error' ? styles.resultError : styles.resultWaiting}>
          {state === 'success' ? 'Paiement confirmé' : state === 'error' ? 'Paiement non confirmé' : 'Vérification en cours'}
        </p>
        <h1>{message}</h1>
        {state !== 'checking' && <div className={styles.resultActions}>
          {state === 'success' ? <Link className={styles.continue} href={localePath('/profile', locale)}>Voir mon abonnement</Link> : <Link className={styles.continue} href={localePath('/subscriptions', locale)}>Réessayer</Link>}
        </div>}
      </section>
    </main>
  );
}
