import { payByTestCard } from './cardPaymentService';
import { startFlutterwaveCheckout } from './flutterwaveService';
import { payWithLumicash } from './lumicashMockService';
import { renderPaypalCheckout } from './paypalService';

export type PaymentMethod = 'card' | 'paypal' | 'lumicash' | 'flutterwave';

export const paymentProviders: Record<PaymentMethod, { name: string; integration: string }> = {
  card: { name: 'Carte bancaire', integration: 'cardPaymentService' },
  paypal: { name: 'PayPal', integration: 'paypalService' },
  lumicash: { name: 'Lumicash', integration: 'lumicashMockService' },
  flutterwave: { name: 'Flutterwave', integration: 'flutterwaveService' },
};

export async function processPayment(method: PaymentMethod, input: {
  planType: string;
  onMessage: (message: string) => void;
  card?: { card_number: string; expiry: string; cvc: string; cardholder: string };
  lumicash?: { phone: string; pin: string };
  paypalContainer?: HTMLElement;
}) {
  switch (method) {
    case 'card':
      if (!input.card) throw new Error('Saisissez les informations de la carte de test.');
      return payByTestCard({ plan_type: input.planType, ...input.card });
    case 'lumicash':
      if (!input.lumicash) throw new Error('Saisissez les informations Lumicash.');
      return payWithLumicash({ plan_type: input.planType, ...input.lumicash });
    case 'flutterwave':
      return startFlutterwaveCheckout(input.planType, input.onMessage);
    case 'paypal':
      if (!input.paypalContainer) throw new Error('Le bouton PayPal Sandbox officiel est indisponible.');
      return renderPaypalCheckout(input.paypalContainer, input.planType, input.onMessage);
  }
}
