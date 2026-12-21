import { apiRequest } from './api';
import type { PaymentReceipt } from './cardPaymentService';

declare global {
  interface Window {
    FlutterwaveCheckout?: (options: Record<string, unknown>) => { close: () => void };
  }
}

type Checkout = { payment_id: number; public_key: string; tx_ref: string; amount: string; currency: string; email: string; name: string };

function loadFlutterwave(): Promise<void> {
  if (window.FlutterwaveCheckout) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const existing = document.querySelector<HTMLScriptElement>('script[data-flutterwave-sdk]');
    if (existing) {
      existing.addEventListener('load', () => resolve(), { once: true });
      existing.addEventListener('error', () => reject(new Error('Flutterwave Checkout ne se charge pas.')), { once: true });
      return;
    }
    const script = document.createElement('script');
    script.src = 'https://checkout.flutterwave.com/v3.js';
    script.async = true;
    script.dataset.flutterwaveSdk = 'true';
    script.onload = () => resolve();
    script.onerror = () => reject(new Error('Flutterwave Checkout ne se charge pas.'));
    document.head.appendChild(script);
  });
}

export async function startFlutterwaveCheckout(planType: string, onMessage: (message: string) => void) {
  const checkout = await apiRequest<Checkout>('payments/flutterwave/initialize/', {
    method: 'POST', body: JSON.stringify({ plan_type: planType }),
  });
  await loadFlutterwave();
  if (!window.FlutterwaveCheckout) throw new Error('Flutterwave Checkout est indisponible.');
  let completed = false;
  window.FlutterwaveCheckout({
    public_key: checkout.public_key,
    tx_ref: checkout.tx_ref,
    amount: checkout.amount,
    currency: checkout.currency,
    payment_options: 'card',
    customer: { email: checkout.email, name: checkout.name },
    customizations: { title: 'Centlewood', description: `Abonnement ${planType}` },
    callback: async (result: { status?: string; transaction_id?: number | string; id?: number | string }) => {
      completed = true;
      if (result.status !== 'successful' || !(result.transaction_id ?? result.id)) {
        onMessage('Le paiement Flutterwave a échoué ou a été annulé.');
        return;
      }
      try {
        const receipt = await apiRequest<PaymentReceipt>('payments/flutterwave/verify/', {
          method: 'POST', body: JSON.stringify({ tx_ref: checkout.tx_ref, transaction_id: result.transaction_id ?? result.id }),
        });
        onMessage(`Reçu ${receipt.transaction_id} · Abonnement ${receipt.plan_type} activé.`);
      } catch (error) {
        onMessage(error instanceof Error ? error.message : 'La vérification Flutterwave a échoué.');
      }
    },
    onclose: (incomplete: boolean) => {
      if (incomplete && !completed) onMessage('Paiement Flutterwave annulé.');
    },
  });
}
