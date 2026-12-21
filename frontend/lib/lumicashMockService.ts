import { apiRequest } from './api';
import type { PaymentReceipt } from './cardPaymentService';

export function payWithLumicash(input: { plan_type: string; phone: string; pin: string }) {
  return apiRequest<PaymentReceipt & { message: string }>('mock-lumicash/pay/', {
    method: 'POST', body: JSON.stringify(input),
  });
}
