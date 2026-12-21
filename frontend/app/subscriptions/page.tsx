'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useCallback, useEffect, useState } from 'react';
import { useI18n } from '../../components/I18nProvider';
import { hasAuthTokens } from '../../lib/api';
import { localePath } from '../../lib/i18n';
import PaypalSandboxButton from '../../components/PaypalSandboxButton';
import { paymentProviders, processPayment, type PaymentMethod } from '../../lib/paymentProcessor';
import styles from './subscriptions.module.css';

const plans = [
  { id: 'daily', title: 'Abonnement Journalier', price: '$1.49', period: '/ jour', bif: '≈ 4,125 BIF', quality: 'Qualité HD', screens: '1 écran à la fois', profiles: '1 profil', featured: false },
  { id: 'weekly', title: 'Abonnement Hebdomadaire', price: '$3.99', period: '/ semaine', bif: '≈ 11,040 BIF', quality: 'Qualité HD', screens: '1 écran à la fois', profiles: '1 profil', featured: false },
  { id: 'monthly', title: 'Abonnement Mensuel', price: '$8.99', period: '/ mois', bif: '≈ 24,875 BIF', quality: 'Qualité Full HD', screens: '2 écrans à la fois', profiles: '2 profils', featured: true },
  { id: 'yearly', title: 'Abonnement Annuel', price: '$89.99', period: '/ an', bif: '≈ 248,750 BIF', quality: 'Qualité Ultra HD (4K)', screens: '4 écrans à la fois', profiles: '4 profils', featured: false },
] as const;

const paymentMethods = [
  { id: 'card', name: 'Carte bancaire', logo: 'VISA  ·  Mastercard  ·  AMEX' },
  { id: 'paypal', name: 'PayPal', logo: 'PayPal' },
  { id: 'lumicash', name: 'Lumicash', logo: '◉ LUMICASH' },
  { id: 'flutterwave', name: 'Flutterwave', logo: '◉ Flutterwave' },
] as const;

export default function SubscriptionsPage() {
  const { locale } = useI18n();
  const router = useRouter();
  const [selectedPlan, setSelectedPlan] = useState<(typeof plans)[number]['id'] | null>(null);
  const [paymentMethod, setPaymentMethod] = useState<PaymentMethod>('flutterwave');
  const [message, setMessage] = useState('');
  const [startingPayment, setStartingPayment] = useState(false);
  const [lumicashOpen, setLumicashOpen] = useState(false);
  const [phone, setPhone] = useState('');
  const [pin, setPin] = useState('');
  const [cardFields, setCardFields] = useState({ card_number: '', expiry: '', cvc: '', cardholder: '' });
  const [cardOpen, setCardOpen] = useState(false);
  const onPaymentMessage = useCallback((nextMessage: string) => {
    setMessage(nextMessage);
    if (nextMessage.includes('activé')) setSelectedPlan(null);
  }, []);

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
  const validLumitelPhone = /^(61|62|68|69)\d{6}$/.test(phone);

  async function continuePayment() {
    if (!selectedPlan) return;
    setMessage('');
    if (paymentMethod === 'card') {
      setCardOpen(true);
      return;
    }
    if (paymentMethod === 'lumicash') {
      setLumicashOpen(true);
      return;
    }
    if (paymentMethod === 'paypal') return;
    setStartingPayment(true);
    try {
      await processPayment('flutterwave', { planType: selectedPlan, onMessage: onPaymentMessage });
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Impossible de démarrer le paiement Flutterwave.');
    } finally {
      setStartingPayment(false);
    }
  }

  async function submitCard() {
    if (!selectedPlan) return;
    setStartingPayment(true);
    setMessage('');
    try {
      const result = await processPayment('card', { planType: selectedPlan, onMessage: onPaymentMessage, card: cardFields }) as { status: string; message?: string; transaction_id?: string; plan_type?: string };
      if (result.status === 'SUCCESS') {
        setCardOpen(false);
        onPaymentMessage(`Reçu ${result.transaction_id} · Abonnement ${result.plan_type} activé.`);
      } else setMessage(result.message || 'Carte refusée.');
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Le paiement carte a échoué.');
    } finally {
      setStartingPayment(false);
      setCardFields((current) => ({ ...current, cvc: '' }));
    }
  }

  async function submitLumicash() {
    if (!selectedPlan) return;
    setStartingPayment(true);
    setMessage('');
    try {
      const result = await processPayment('lumicash', { planType: selectedPlan, onMessage: onPaymentMessage, lumicash: { phone, pin } }) as { status: string; message?: string; transaction_id?: string };
      setLumicashOpen(false);
      onPaymentMessage(result.status === 'SUCCESS' ? `Reçu ${result.transaction_id} · Paiement Lumicash validé. Abonnement ${planForPayment?.title} activé.` : result.message || 'Paiement Lumicash refusé.');
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Le paiement Lumicash a échoué.');
    } finally {
      setStartingPayment(false);
      setPin('');
    }
  }

  return (
    <main className={styles.page}>
      <div className={styles.container}>
        <header className={`${styles.heading} ${selectedPlan ? styles.paymentHeading : ''}`}>
          {selectedPlan && <button className={styles.back} type="button" onClick={() => { setSelectedPlan(null); setMessage(''); }}>← Retour aux abonnements</button>}
          {selectedPlan ? <><h1>Choisissez votre mode de paiement</h1><p>{planForPayment?.title} · {planForPayment?.price} {planForPayment?.period} · {planForPayment?.bif}</p></> : <><h1>Choisissez votre <span>abonnement</span></h1><p>Simple, flexible et sans engagement.</p></>}
        </header>

        {message && <p className={styles.message} role="status">{message}</p>}
        {selectedPlan && <span className={styles.testBadge}>ENVIRONNEMENT DE TEST ACTIF</span>}

        {selectedPlan ? <section className={styles.paymentOptions} aria-label="Modes de paiement">
          {paymentMethods.map((method) => <label className={`${styles.paymentOption} ${paymentMethod === method.id ? styles.paymentSelected : ''}`} key={method.id}>
            <input type="radio" name="payment-method" value={method.id} checked={paymentMethod === method.id} onChange={() => setPaymentMethod(method.id)} />
            <span className={styles.paymentName}>{paymentProviders[method.id].name}</span>
            <span className={`${styles.paymentLogos} ${method.id === 'lumicash' ? styles.logos_lumicash : method.id === 'paypal' ? styles.logos_paypal : method.id === 'flutterwave' ? styles.logos_flutterwave : ''}`} aria-hidden="true">
              {method.id === 'card' ? <><span className={styles.visa}>VISA</span><span className={styles.mastercard}><i /><i /></span><span className={styles.amex}>AMEX</span></> : method.logo}
            </span>
          </label>)}
          <p className={styles.paymentNotice}>Chaque fournisseur confirme le paiement en mode test avant l’activation de l’abonnement.</p>
          {paymentMethod === 'paypal' && selectedPlan && <PaypalSandboxButton planType={selectedPlan} onMessage={onPaymentMessage} />}
        </section> : <section className={styles.grid} aria-label="Formules d’abonnement">
          {plans.map((plan) => <article className={`${styles.card} ${plan.featured ? styles.featured : ''}`} key={plan.id}>
            {plan.featured && <div className={styles.badge}>LE PLUS POPULAIRE</div>}
            <h2>{plan.title}</h2><p className={styles.price}><strong>{plan.price}</strong><span>{plan.period}</span></p>
            <p className={styles.bif}>{plan.bif}</p>
            <ul className={styles.features}><li>Accès illimité à tout le catalogue</li><li>{plan.quality}</li><li>{plan.screens}</li><li>{plan.profiles}</li><li>Annulable à tout moment</li></ul>
            <button className={styles.choose} type="button" onClick={() => choosePlan(plan.id)}>Choisir ce plan</button>
          </article>)}
        </section>}

        {selectedPlan && <>{paymentMethod !== 'paypal' && <button className={styles.continue} type="button" disabled={startingPayment} onClick={() => void continuePayment()}>
          {startingPayment ? 'Connexion en cours…' : `Continuer avec ${paymentProviders[paymentMethod].name}`}
        </button>}</>}
        {!selectedPlan && <p className={styles.accountLink}>Déjà abonné ? <Link href={localePath('/profile', locale)}>Gérer mon abonnement</Link></p>}

        {lumicashOpen && <div className={styles.modalBackdrop} role="presentation"><section className={styles.modal} role="dialog" aria-modal="true" aria-labelledby="lumicash-title">
          <button className={styles.modalClose} type="button" onClick={() => { if (!startingPayment) setLumicashOpen(false); }} aria-label="Fermer">×</button>
          <span className={styles.testBadge}>MODE TEST</span><h2 id="lumicash-title">Paiement Lumicash</h2>
          <p>Entrez votre numéro Lumitel et votre code PIN pour simuler le paiement.</p>
          <label>Numéro Lumitel<input autoComplete="tel" inputMode="numeric" maxLength={8} placeholder="68000000" value={phone} onChange={(event) => setPhone(event.target.value.replace(/\D/g, '').slice(0, 8))} /></label>
          <label>Code PIN<input autoComplete="off" inputMode="numeric" type="password" maxLength={4} placeholder="••••" value={pin} onChange={(event) => setPin(event.target.value.replace(/\D/g, '').slice(0, 4))} /></label>
          {message && <p role="alert">{message}</p>}
          <button className={styles.continue} type="button" disabled={startingPayment || !validLumitelPhone || pin.length !== 4} onClick={() => void submitLumicash()}>{startingPayment ? 'Validation USSD en cours…' : `Payer ${planForPayment?.price}`}</button>
          {startingPayment && <p role="status">Validation USSD en cours…</p>}
        </section></div>}
        {cardOpen && <div className={styles.modalBackdrop} role="presentation"><form className={styles.modal} aria-labelledby="card-title" onSubmit={(event) => { event.preventDefault(); void submitCard(); }}>
          <button className={styles.modalClose} type="button" onClick={() => { if (!startingPayment) setCardOpen(false); }} aria-label="Fermer">×</button>
          <span className={styles.testBadge}>ENVIRONNEMENT DE TEST ACTIF</span><h2 id="card-title">Carte bancaire de test</h2>
          <p>Simulation locale : utilisez 4242 4242 4242 4242 pour réussir ou un numéro finissant par 0002 pour simuler un refus. Aucune donnée de carte n’est enregistrée.</p>
          <label>Nom du titulaire<input autoComplete="off" value={cardFields.cardholder} onChange={(event) => setCardFields({ ...cardFields, cardholder: event.target.value })} required /></label>
          <label>Numéro de carte<input autoComplete="off" inputMode="numeric" maxLength={23} placeholder="4242 4242 4242 4242" value={cardFields.card_number} onChange={(event) => setCardFields({ ...cardFields, card_number: event.target.value.replace(/[^\d ]/g, '').slice(0, 23) })} required /></label>
          <div className={styles.cardDetails}><label>Expiration<input autoComplete="cc-exp" inputMode="numeric" maxLength={5} placeholder="MM/AA" value={cardFields.expiry} onChange={(event) => setCardFields({ ...cardFields, expiry: event.target.value.replace(/[^\d/]/g, '').slice(0, 5) })} required /></label>
            <label>CVC<input autoComplete="cc-csc" inputMode="numeric" type="password" maxLength={4} value={cardFields.cvc} onChange={(event) => setCardFields({ ...cardFields, cvc: event.target.value.replace(/\D/g, '').slice(0, 4) })} required /></label></div>
          {message && <p role="alert">{message}</p>}
          <button className={styles.continue} type="submit" disabled={startingPayment}>{startingPayment ? 'Traitement de test…' : `Payer ${planForPayment?.price}`}</button>
        </form></div>}
      </div>
    </main>
  );
}
