'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useEffect, useState } from 'react';
import { useI18n } from '../../components/I18nProvider';
import { apiRequest, hasAuthTokens } from '../../lib/api';
import { localePath } from '../../lib/i18n';
import styles from './subscriptions.module.css';

const plans = [
  { id: 'daily', title: 'Abonnement Journalier', price: '$1.49', period: '/ jour', bif: '≈ 4,125 BIF', quality: 'Qualité HD', screens: '1 écran à la fois', profiles: '1 profil', featured: false },
  { id: 'weekly', title: 'Abonnement Hebdomadaire', price: '$3.99', period: '/ semaine', bif: '≈ 11,040 BIF', quality: 'Qualité HD', screens: '1 écran à la fois', profiles: '1 profil', featured: false },
  { id: 'monthly', title: 'Abonnement Mensuel', price: '$8.99', period: '/ mois', bif: '≈ 24,875 BIF', quality: 'Qualité Full HD', screens: '2 écrans à la fois', profiles: '2 profils', featured: true },
  { id: 'yearly', title: 'Abonnement Annuel', price: '$89.99', period: '/ an', bif: '≈ 248,750 BIF', quality: 'Qualité Ultra HD (4K)', screens: '4 écrans à la fois', profiles: '4 profils', featured: false },
] as const;

const paymentMethods = [
  { id: 'card', name: 'Carte bancaire', logos: ['VISA', 'MASTERCARD', 'AMEX'] },
  { id: 'paypal', name: 'PayPal', logos: ['PayPal'] },
  { id: 'lumicash', name: 'Lumicash', logos: ['◉ LUMICASH'] },
  { id: 'flutterwave', name: 'Flutterwave', logos: ['◉ Flutterwave'] },
] as const;

export default function SubscriptionsPage() {
  const { locale } = useI18n();
  const router = useRouter();
  const [selectedPlan, setSelectedPlan] = useState<(typeof plans)[number]['id'] | null>(null);
  const [paymentMethod, setPaymentMethod] = useState<string>('lumicash');
  const [message, setMessage] = useState('');
  const [startingPayment, setStartingPayment] = useState(false);

  useEffect(() => {
    const requestedPlan = new URLSearchParams(window.location.search).get('plan');
    const validPlan = plans.find((plan) => plan.id === requestedPlan);
    if (validPlan && hasAuthTokens()) setSelectedPlan(validPlan.id);
  }, []);

  function choosePlan(planType: (typeof plans)[number]['id']) {
    if (!hasAuthTokens()) {
      router.push(`${localePath('/login', locale)}?next=${encodeURIComponent(localePath('/subscriptions', locale))}`);
      return;
    }
    setMessage('');
    setSelectedPlan(planType);
  }

  const planForPayment = plans.find((plan) => plan.id === selectedPlan);

  async function continuePayment() {
    if (paymentMethod !== 'flutterwave') {
      setMessage(`${paymentMethods.find((method) => method.id === paymentMethod)?.name} n’est pas encore connecté. Choisis Flutterwave pour payer en ligne.`);
      return;
    }
    if (!selectedPlan) return;
    setStartingPayment(true);
    setMessage('');
    try {
      const result = await apiRequest<{ checkout_url: string }>('payments/flutterwave/initialize/', {
        method: 'POST',
        body: JSON.stringify({ plan_type: selectedPlan, locale }),
      });
      const checkout = new URL(result.checkout_url);
      if (checkout.protocol !== 'https:' || checkout.hostname !== 'checkout.flutterwave.com') {
        throw new Error('Flutterwave a retourné une adresse de paiement invalide.');
      }
      window.location.assign(checkout.toString());
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Impossible de démarrer le paiement Flutterwave.');
      setStartingPayment(false);
    }
  }

  return (
    <main className={styles.page}>
      <div className={styles.container}>
        <header className={`${styles.heading} ${selectedPlan ? styles.paymentHeading : ''}`}>
          {selectedPlan && <button className={styles.back} type="button" onClick={() => { setSelectedPlan(null); setMessage(''); }}>← Retour aux abonnements</button>}
          {selectedPlan ? <>
            <h1>Choisissez votre mode de paiement</h1>
            <p>{planForPayment?.title} · {planForPayment?.price} {planForPayment?.period} · {planForPayment?.bif}</p>
          </> : <>
          <h1>Choisissez votre <span>abonnement</span></h1>
          <p>Simple, flexible et sans engagement.</p>
          </>}
        </header>

        {message && <p className={styles.message} role="alert">{message}</p>}

        {selectedPlan ? <section className={styles.paymentOptions} aria-label="Modes de paiement">
          {paymentMethods.map((method) => <label className={`${styles.paymentOption} ${paymentMethod === method.id ? styles.paymentSelected : ''}`} key={method.id}>
            <input type="radio" name="payment-method" value={method.id} checked={paymentMethod === method.id} onChange={() => setPaymentMethod(method.id)} />
            <span className={styles.paymentName}>{method.name}</span>
            <span className={`${styles.paymentLogos} ${method.id === 'paypal' ? styles.logos_paypal : ''} ${method.id === 'lumicash' ? styles.logos_lumicash : ''} ${method.id === 'flutterwave' ? styles.logos_flutterwave : ''}`} aria-hidden="true">
              {method.id === 'card' ? <><span className={styles.visa}>VISA</span><span className={styles.mastercard}><i /><i /></span><span className={styles.amex}>AMEX</span></> : method.logos.map((logo) => <span key={logo}>{logo}</span>)}
            </span>
          </label>)}
          <p className={styles.paymentNotice}>Sélectionnez un moyen de paiement. Le paiement en ligne sera activé après la connexion du fournisseur.</p>
        </section> : <section className={styles.grid} aria-label="Formules d’abonnement">
          {plans.map((plan) => (
            <article className={`${styles.card} ${plan.featured ? styles.featured : ''}`} key={plan.id}>
              {plan.featured && <div className={styles.badge}>LE PLUS POPULAIRE</div>}
              <h2>{plan.title}</h2>
              <p className={styles.price}><strong>{plan.price}</strong><span>{plan.period}</span></p>
              <p className={styles.bif}>{plan.bif}</p>
              <ul className={styles.features}>
                <li>Accès illimité à tout le catalogue</li>
                <li>{plan.quality}</li>
                <li>{plan.screens}</li>
                <li>{plan.profiles}</li>
                <li>Annulable à tout moment</li>
              </ul>
              <button className={styles.choose} type="button" onClick={() => choosePlan(plan.id)}>
                Choisir ce plan
              </button>
            </article>
          ))}
        </section>}

        {selectedPlan && <button className={styles.continue} type="button" disabled={startingPayment} onClick={() => void continuePayment()}>
          {startingPayment ? 'Connexion ? Flutterwave?' : `Continuer avec ${paymentMethods.find((method) => method.id === paymentMethod)?.name}`}
        </button>}

        {!selectedPlan && <p className={styles.accountLink}>Déjà abonné ? <Link href={localePath('/profile', locale)}>Gérer mon abonnement</Link></p>}
      </div>
    </main>
  );
}
