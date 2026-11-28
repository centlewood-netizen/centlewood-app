import json
import logging
import uuid
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import PaymentAttempt
from .services import subscribe_user

logger = logging.getLogger(__name__)

PLAN_PRICES_USD = {
    'daily': Decimal('1.49'),
    'weekly': Decimal('3.99'),
    'monthly': Decimal('8.99'),
    'yearly': Decimal('89.99'),
}
FLUTTERWAVE_API = 'https://api.flutterwave.com/v3'


class PaymentConfigurationError(Exception):
    pass


class PaymentProviderError(Exception):
    pass


def _flutterwave_request(path, *, method='GET', payload=None):
    secret = getattr(settings, 'FLUTTERWAVE_SECRET_KEY', '')
    if not secret:
        raise PaymentConfigurationError('Flutterwave n’est pas configuré sur le serveur.')
    body = json.dumps(payload).encode('utf-8') if payload is not None else None
    request = Request(
        f'{FLUTTERWAVE_API}{path}',
        data=body,
        method=method,
        headers={
            'Authorization': f'Bearer {secret}',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
        },
    )
    try:
        with urlopen(request, timeout=20) as response:
            result = json.loads(response.read().decode('utf-8'))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        logger.warning('Flutterwave request failed (%s).', type(exc).__name__)
        raise PaymentProviderError('Flutterwave est momentanément indisponible. Réessaie dans quelques instants.') from exc
    if not isinstance(result, dict):
        raise PaymentProviderError('Réponse Flutterwave invalide.')
    return result


def initialize_flutterwave_payment(*, user, plan_type, locale='fr'):
    if plan_type not in PLAN_PRICES_USD:
        raise ValueError('Formule d’abonnement invalide.')
    if locale not in {'fr', 'en', 'sw', 'rn'}:
        locale = 'fr'

    currency = getattr(settings, 'FLUTTERWAVE_CURRENCY', 'USD').upper()
    if currency != 'USD':
        raise PaymentConfigurationError('La devise configurée pour Flutterwave ne correspond pas aux prix actuels en dollars.')
    amount = PLAN_PRICES_USD[plan_type]
    tx_ref = f'centlewood-{uuid.uuid4().hex}'
    payment = PaymentAttempt.objects.create(
        user=user, plan_type=plan_type, tx_ref=tx_ref, amount=amount, currency=currency,
    )

    frontend_base = getattr(settings, 'FRONTEND_BASE_URL', '').rstrip('/')
    if not frontend_base:
        if settings.DEBUG:
            frontend_base = 'http://127.0.0.1:3000'
        else:
            frontend_base = f"https://{settings.SITE_DOMAIN.strip('/')}"
    callback_url = f'{frontend_base}/{locale}/subscriptions/payment-result/'
    full_name = user.get_full_name().strip() or user.get_username()
    try:
        result = _flutterwave_request('/payments', method='POST', payload={
            'tx_ref': tx_ref,
            'amount': str(amount),
            'currency': currency,
            'redirect_url': callback_url,
            'payment_options': getattr(settings, 'FLUTTERWAVE_PAYMENT_OPTIONS', 'card'),
            'customer': {'email': user.email, 'name': full_name},
            'customizations': {
                'title': 'Centlewood',
                'description': f"Abonnement {plan_type}",
            },
        })
    except (PaymentConfigurationError, PaymentProviderError):
        payment.status = 'failed'
        payment.save(update_fields=['status'])
        raise

    link = (result.get('data') or {}).get('link')
    parsed_link = urlsplit(link or '')
    if result.get('status') != 'success' or parsed_link.scheme != 'https' or parsed_link.hostname != 'checkout.flutterwave.com':
        payment.status = 'failed'
        payment.save(update_fields=['status'])
        logger.warning('Flutterwave did not return a valid hosted checkout link.')
        raise PaymentProviderError('Flutterwave n’a pas fourni de lien de paiement valide.')

    payment.checkout_url = link
    payment.save(update_fields=['checkout_url'])
    return payment


def confirm_flutterwave_payment(*, user, tx_ref, transaction_id):
    if not str(transaction_id).isdigit():
        raise ValueError('Identifiant de transaction invalide.')
    payment = PaymentAttempt.objects.filter(user=user, tx_ref=tx_ref, provider='flutterwave').first()
    if payment is None:
        raise ValueError('Paiement introuvable pour ce compte.')
    if payment.status == 'successful':
        return payment

    result = _flutterwave_request(f'/transactions/{transaction_id}/verify')
    details = result.get('data') or {}
    try:
        paid_amount = Decimal(str(details.get('amount', '0')))
    except (InvalidOperation, TypeError):
        paid_amount = Decimal('0')
    is_valid = (
        result.get('status') == 'success'
        and details.get('status') == 'successful'
        and details.get('tx_ref') == payment.tx_ref
        and str(details.get('currency', '')).upper() == payment.currency
        and paid_amount >= payment.amount
    )
    if not is_valid:
        if details.get('status') in {'failed', 'cancelled'}:
            payment.status = 'failed'
            payment.provider_transaction_id = str(transaction_id)
            payment.save(update_fields=['status', 'provider_transaction_id'])
        raise ValueError('Le paiement n’a pas été confirmé par Flutterwave.')

    with transaction.atomic():
        payment = PaymentAttempt.objects.select_for_update().get(pk=payment.pk, user=user)
        if payment.status == 'successful':
            return payment
        subscription = subscribe_user(user, payment.plan_type)
        payment.status = 'successful'
        payment.provider_transaction_id = str(transaction_id)
        payment.subscription = subscription
        payment.paid_at = timezone.now()
        payment.save(update_fields=['status', 'provider_transaction_id', 'subscription', 'paid_at'])
        return payment
