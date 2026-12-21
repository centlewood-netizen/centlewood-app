import re
import time
import uuid

from .models import PaymentAttempt
from .flutterwave_service import PLAN_PRICES_USD
from .services import activate_user_subscription


PHONE_PATTERN = re.compile(r'^(?:61|62|68|69)\d{6}$')


def pay_with_lumicash_mock(*, user, plan_type, phone, pin):
    """Local Lumitel USSD simulation. Replace this service when Lumicash is available."""
    if plan_type not in PLAN_PRICES_USD:
        raise ValueError('Formule d’abonnement invalide.')
    if not isinstance(phone, str) or not PHONE_PATTERN.fullmatch(phone):
        raise ValueError('Saisissez un numéro Lumitel valide de 8 chiffres (61, 62, 68 ou 69).')
    if not isinstance(pin, str) or not re.fullmatch(r'\d{4}', pin):
        raise ValueError('Le code PIN doit contenir 4 chiffres.')

    time.sleep(3)
    tx_ref = f'lumicash-test-{uuid.uuid4().hex}'
    payment = PaymentAttempt.objects.create(
        user=user, provider='lumicash_mock', plan_type=plan_type,
        tx_ref=tx_ref, amount=PLAN_PRICES_USD[plan_type], currency='USD',
    )
    if phone.endswith('99'):
        payment.status = 'failed'
        payment.save(update_fields=['status'])
        return {'status': 'FAILED', 'message': 'Solde insuffisant ou PIN incorrect'}

    transaction_id = 'LUMI-TEST-98765' if phone.endswith('00') else f'LUMI-TEST-{uuid.uuid4().hex[:8].upper()}'
    activate_user_subscription(
        user_id=user.pk, plan_id=plan_type, transaction_id=transaction_id,
        provider='lumicash_mock', payment_attempt_id=payment.pk,
    )

    return {'status': 'SUCCESS', 'transaction_id': transaction_id}
