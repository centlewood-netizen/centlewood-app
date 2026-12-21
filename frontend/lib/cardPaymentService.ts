import { apiRequest } from './api';

export type PaymentReceipt = {
  status: 'SUCCESS';
  transaction_id: string;
  provider: string;
  plan_type: string;
  subscription_id: number;
  message?: string;
};

export function payByTestCard(input: {
  plan_type: string; card_number: string; expiry: string; cvc: string; cardholder: string;
}) {
  return apiRequest<PaymentReceipt>('payments/card/pay/', { method: 'POST', body: JSON.stringify(input) });
}
