import re
import uuid
from datetime import date

from .flutterwave_service import PLAN_PRICES_USD
from .models import PaymentAttempt
from .services import activate_user_subscription


def process_test_card(*, user, plan_type, card_number, expiry_month, expiry_year, cvc, cardholder):
    """Accept only the documented local test PAN; never persist submitted card data."""
    if plan_type not in PLAN_PRICES_USD:
        raise ValueError('Formule d’abonnement invalide.')
    digits = re.sub(r'\D', '', card_number or '')
    if not cardholder or len(digits) < 12 or len(digits) > 19:
        raise ValueError('Vérifiez le nom et le numéro de carte de test.')
    try:
        month, year = int(expiry_month), int(expiry_year)
    except (TypeError, ValueError):
        raise ValueError('Date d’expiration invalide.')
    today = date.today()
    if not 1 <= month <= 12 or year < today.year or (year == today.year and month < today.month):
        raise ValueError('La carte de test est expirée.')
    if not re.fullmatch(r'\d{3,4}', cvc or ''):
        raise ValueError('Le CVC doit contenir 3 ou 4 chiffres.')

    payment = PaymentAttempt.objects.create(
        user=user, provider='card', plan_type=plan_type,
        tx_ref=f'card-test-{uuid.uuid4().hex}', amount=PLAN_PRICES_USD[plan_type], currency='USD',
    )
    if digits.endswith('0002'):
        payment.status = 'failed'
        payment.save(update_fields=['status'])
        return {'status': 'FAILED', 'message': 'Carte refusée (simulation de test).'}
    if digits != '4242424242424242':
        payment.status = 'failed'
        payment.save(update_fields=['status'])
        return {'status': 'FAILED', 'message': 'Carte de test non reconnue. Utilisez 4242 4242 4242 4242.'}

    transaction_id = f'CARD-TEST-{uuid.uuid4().hex[:12].upper()}'
    payment = activate_user_subscription(
        user_id=user.pk, plan_id=plan_type, transaction_id=transaction_id,
        provider='card', payment_attempt_id=payment.pk,
    )
    return {
        'status': 'SUCCESS', 'transaction_id': transaction_id,
        'message': 'Paiement carte de test validé', 'plan_type': plan_type,
        'subscription_id': payment.subscription_id,
    }
