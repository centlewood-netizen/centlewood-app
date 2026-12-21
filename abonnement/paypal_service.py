import base64
import json
import logging
import uuid
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from urllib.parse import urlencode

from django.conf import settings

from .flutterwave_service import PLAN_PRICES_USD, PaymentConfigurationError, PaymentProviderError
from .models import PaymentAttempt
from .services import activate_user_subscription


logger = logging.getLogger(__name__)
PAYPAL_API = 'https://api-m.sandbox.paypal.com'


def _paypal_request(path, *, method='GET', payload=None):
    client_id = getattr(settings, 'PAYPAL_SANDBOX_CLIENT_ID', '')
    client_secret = getattr(settings, 'PAYPAL_SANDBOX_CLIENT_SECRET', '')
    if not client_id or not client_secret or client_id == 'sb':
        raise PaymentConfigurationError(
            'Ajoutez PAYPAL_SANDBOX_CLIENT_ID et PAYPAL_SANDBOX_CLIENT_SECRET dans .env, puis redémarrez Django.'
        )
    credentials = base64.b64encode(f'{client_id}:{client_secret}'.encode()).decode()
    token_request = Request(
        f'{PAYPAL_API}/v1/oauth2/token',
        data=urlencode({'grant_type': 'client_credentials'}).encode(),
        method='POST',
        headers={'Authorization': f'Basic {credentials}', 'Content-Type': 'application/x-www-form-urlencoded'},
    )
    try:
        with urlopen(token_request, timeout=20) as response:
            token_payload = json.loads(response.read().decode())
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        logger.warning('PayPal sandbox OAuth failed (%s).', type(exc).__name__)
        raise PaymentProviderError('Authentification PayPal Sandbox impossible.') from exc
    access_token = token_payload.get('access_token') if isinstance(token_payload, dict) else None
    if not access_token:
        raise PaymentProviderError('PayPal Sandbox n’a pas retourné de jeton API.')
    body = json.dumps(payload).encode() if payload is not None else None
    request = Request(
        f'{PAYPAL_API}{path}', data=body, method=method,
        headers={
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json', 'Accept': 'application/json',
        },
    )
    try:
        with urlopen(request, timeout=20) as response:
            result = json.loads(response.read().decode())
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        logger.warning('PayPal sandbox request failed (%s).', type(exc).__name__)
        raise PaymentProviderError('PayPal Sandbox est momentanément indisponible.') from exc
    if not isinstance(result, dict):
        raise PaymentProviderError('Réponse PayPal invalide.')
    return result


def create_paypal_order(*, user, plan_type):
    if plan_type not in PLAN_PRICES_USD:
        raise ValueError('Formule d’abonnement invalide.')
    tx_ref = f'paypal-{uuid.uuid4().hex}'
    payment = PaymentAttempt.objects.create(
        user=user, provider='paypal', plan_type=plan_type,
        tx_ref=tx_ref, amount=PLAN_PRICES_USD[plan_type], currency='USD',
    )
    try:
        result = _paypal_request('/v2/checkout/orders', method='POST', payload={
            'intent': 'CAPTURE',
            'purchase_units': [{
                'reference_id': tx_ref,
                'custom_id': str(payment.pk),
                'description': f'Abonnement Centlewood {plan_type}',
                'amount': {'currency_code': 'USD', 'value': str(payment.amount)},
            }],
            'application_context': {'brand_name': 'Centlewood', 'user_action': 'PAY_NOW'},
        })
    except (PaymentConfigurationError, PaymentProviderError):
        payment.status = 'failed'
        payment.save(update_fields=['status'])
        raise
    order_id = result.get('id')
    if result.get('status') != 'CREATED' or not order_id:
        payment.status = 'failed'
        payment.save(update_fields=['status'])
        raise PaymentProviderError('PayPal n’a pas créé la commande Sandbox.')
    payment.checkout_url = order_id
    payment.save(update_fields=['checkout_url'])
    return payment


def capture_paypal_order(*, user, order_id):
    if not isinstance(order_id, str) or not order_id or len(order_id) > 200:
        raise ValueError('Commande PayPal invalide.')
    payment = PaymentAttempt.objects.filter(
        user=user, provider='paypal', checkout_url=order_id,
    ).first()
    if payment is None:
        raise ValueError('Commande PayPal introuvable pour ce compte.')
    if payment.status == 'successful':
        return payment
    result = _paypal_request(f'/v2/checkout/orders/{order_id}/capture', method='POST', payload={})
    unit = (result.get('purchase_units') or [{}])[0]
    capture = ((unit.get('payments') or {}).get('captures') or [{}])[0]
    amount = capture.get('amount') or {}
    try:
        captured_amount = Decimal(str(amount.get('value', '0')))
    except (InvalidOperation, TypeError):
        captured_amount = Decimal('0')
    if (
        result.get('id') != order_id
        or result.get('status') != 'COMPLETED'
        or capture.get('status') != 'COMPLETED'
        or amount.get('currency_code') != payment.currency
        or captured_amount != payment.amount
        or not capture.get('id')
    ):
        raise ValueError('PayPal n’a pas confirmé le montant complet de cette commande.')
    return activate_user_subscription(
        user_id=user.pk, plan_id=payment.plan_type, transaction_id=capture['id'],
        provider='paypal', payment_attempt_id=payment.pk,
    )
