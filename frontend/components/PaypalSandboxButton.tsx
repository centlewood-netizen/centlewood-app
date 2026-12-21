'use client';

import { useEffect, useRef, useState } from 'react';
import { processPayment } from '../lib/paymentProcessor';

export default function PaypalSandboxButton({ planType, onMessage }: { planType: string; onMessage: (message: string) => void }) {
  const container = useRef<HTMLDivElement>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    let dispose: (() => void) | undefined;
    if (container.current) {
      void processPayment('paypal', { planType, onMessage, paypalContainer: container.current })
        .then((cleanup) => {
          if (typeof cleanup !== 'function') return;
          if (active) dispose = cleanup;
          else cleanup();
        })
        .catch((reason: unknown) => { if (active) setError(reason instanceof Error ? reason.message : 'PayPal Sandbox indisponible.'); });
    }
    return () => { active = false; dispose?.(); };
  }, [planType, onMessage]);

  return <div className="paypal-sandbox-button">
    {error && <p role="alert">{error}</p>}
    <div ref={container} />
  </div>;
}
