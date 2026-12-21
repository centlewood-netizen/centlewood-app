import { apiRequest } from './api';
import type { PaymentReceipt } from './cardPaymentService';

declare global {
  interface Window { paypal?: PaypalNamespace; }
}

type PaypalNamespace = {
  Buttons: (options: {
    createOrder: () => Promise<string>;
    onApprove: (data: { orderID: string }) => Promise<void>;
    onCancel: () => void;
    onError: (error: Error) => void;
    style?: { layout?: 'vertical' | 'horizontal'; color?: 'gold' | 'blue' | 'silver' | 'white' | 'black'; shape?: 'rect' | 'pill'; label?: 'paypal' };
  }) => { render: (container: HTMLElement) => Promise<void>; close: () => Promise<void> };
};

let paypalScript: Promise<void> | null = null;

async function loadPaypalSandboxSdk() {
  if (window.paypal) return;
  if (!paypalScript) {
    paypalScript = (async () => {
      const { client_id } = await apiRequest<{ client_id: string }>('payments/paypal/config/');
      await new Promise<void>((resolve, reject) => {
        const script = document.createElement('script');
        script.src = `https://www.sandbox.paypal.com/sdk/js?client-id=${encodeURIComponent(client_id)}&currency=USD&intent=capture`;
        script.async = true;
        script.onload = () => resolve();
        script.onerror = () => reject(new Error('Le bouton PayPal Sandbox ne se charge pas.'));
        document.head.appendChild(script);
      });
    })();
  }
  try { await paypalScript; } catch (error) { paypalScript = null; throw error; }
  if (!window.paypal) throw new Error('SDK PayPal Sandbox indisponible.');
}

export async function renderPaypalCheckout(
  container: HTMLElement,
  planType: string,
  onMessage: (message: string) => void,
): Promise<() => void> {
  await loadPaypalSandboxSdk();
  const buttons = window.paypal!.Buttons({
    style: { layout: 'vertical', color: 'gold', shape: 'rect', label: 'paypal' },
    createOrder: async () => {
      const order = await apiRequest<{ id: string }>('payments/paypal/create/', {
        method: 'POST', body: JSON.stringify({ plan_type: planType }),
      });
      return order.id;
    },
    onApprove: async ({ orderID }) => {
      const receipt = await apiRequest<Omit<PaymentReceipt, 'status'> & { status: string }>('payments/paypal/capture/', {
        method: 'POST', body: JSON.stringify({ order_id: orderID }),
      });
      if (receipt.status !== 'COMPLETED') throw new Error('Paiement PayPal non confirmé.');
      onMessage(`Reçu ${receipt.transaction_id} · Abonnement ${receipt.plan_type} activé.`);
    },
    onCancel: () => onMessage('Paiement PayPal annulé. Aucun abonnement n’a été activé.'),
    onError: (error) => onMessage(error.message || 'Une erreur PayPal Sandbox est survenue.'),
  });
  await buttons.render(container);
  return () => { void buttons.close(); };
}
