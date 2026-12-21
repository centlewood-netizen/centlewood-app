from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import call, patch

from django.test import SimpleTestCase, override_settings

from .card_payment_service import process_test_card
from .flutterwave_service import confirm_flutterwave_payment
from .lumicash_mock import pay_with_lumicash_mock
from .paypal_service import capture_paypal_order, create_paypal_order


class FakePayment:
    pk = 17
    user_id = 3
    plan_type = 'monthly'
    amount = 0
    currency = 'USD'
    status = 'pending'
    subscription_id = None
    provider_transaction_id = ''
    checkout_url = ''

    def __init__(self):
        self.status = 'pending'

    def save(self, **kwargs):
        return None


class PaymentProviderSimulationTests(SimpleTestCase):
    def setUp(self):
        self.user = SimpleNamespace(pk=3, email='payment-test@example.com')
        self.expiry_year = date.today().year + 2

    @patch('abonnement.card_payment_service.activate_user_subscription')
    @patch('abonnement.card_payment_service.PaymentAttempt.objects.create')
    def test_card_success_activates_through_shared_service_and_decline_does_not(self, create, activate):
        create.side_effect = [FakePayment(), FakePayment()]
        activate.return_value = SimpleNamespace(subscription_id=23)
        successful = process_test_card(
            user=self.user, plan_type='weekly', card_number='4242 4242 4242 4242',
            expiry_month='12', expiry_year=self.expiry_year,
            cvc='123', cardholder='Test User',
        )
        self.assertEqual(successful['status'], 'SUCCESS')
        self.assertEqual(activate.call_args.kwargs['provider'], 'card')

        declined = process_test_card(
            user=self.user, plan_type='daily', card_number='4000 0000 0000 0002',
            expiry_month='12', expiry_year=self.expiry_year,
            cvc='123', cardholder='Test User',
        )
        self.assertEqual(declined['status'], 'FAILED')
        self.assertEqual(activate.call_count, 1)

    @patch('abonnement.lumicash_mock.time.sleep')
    @patch('abonnement.lumicash_mock.activate_user_subscription')
    @patch('abonnement.lumicash_mock.PaymentAttempt.objects.create')
    def test_lumicash_success_and_insufficient_balance(self, create, activate, mocked_sleep):
        create.side_effect = [FakePayment(), FakePayment()]
        success = pay_with_lumicash_mock(user=self.user, plan_type='weekly', phone='68000000', pin='1234')
        self.assertEqual(success, {'status': 'SUCCESS', 'transaction_id': 'LUMI-TEST-98765'})
        self.assertEqual(activate.call_args.kwargs['provider'], 'lumicash_mock')
        failure = pay_with_lumicash_mock(user=self.user, plan_type='daily', phone='68000099', pin='1234')
        self.assertEqual(failure, {'status': 'FAILED', 'message': 'Solde insuffisant ou PIN incorrect'})
        self.assertEqual([item.args for item in mocked_sleep.call_args_list], [(3,), (3,)])
        self.assertEqual(activate.call_count, 1)

    @override_settings(PAYPAL_SANDBOX_CLIENT_ID='sandbox-client', PAYPAL_SANDBOX_CLIENT_SECRET='sandbox-secret')
    @patch('abonnement.paypal_service.activate_user_subscription')
    @patch('abonnement.paypal_service.PaymentAttempt.objects.filter')
    @patch('abonnement.paypal_service.PaymentAttempt.objects.create')
    @patch('abonnement.paypal_service._paypal_request')
    def test_paypal_sandbox_capture_checks_completion_amount_and_activates(self, request, create, filter_payment, activate):
        payment = FakePayment()
        payment.amount = Decimal('8.99')
        request.return_value = {'id': 'ORDER-TEST-1', 'status': 'CREATED'}
        create.return_value = payment
        created = create_paypal_order(user=self.user, plan_type='monthly')
        self.assertEqual(created.checkout_url, 'ORDER-TEST-1')
        filter_payment.return_value.first.return_value = payment
        request.return_value = {
            'id': 'ORDER-TEST-1', 'status': 'COMPLETED',
            'purchase_units': [{'payments': {'captures': [{
                'id': 'CAPTURE-TEST-1', 'status': 'COMPLETED',
                'amount': {'currency_code': 'USD', 'value': '8.99'},
            }]}}],
        }
        activate.return_value = SimpleNamespace(
            provider_transaction_id='CAPTURE-TEST-1', subscription_id=23,
        )
        captured = capture_paypal_order(user=self.user, order_id='ORDER-TEST-1')
        self.assertEqual(captured.provider_transaction_id, 'CAPTURE-TEST-1')
        self.assertEqual(activate.call_args.kwargs['provider'], 'paypal')

    @override_settings(FLUTTERWAVE_SECRET_KEY='FLWSECK_TEST-example-X')
    @patch('abonnement.flutterwave_service.activate_user_subscription')
    @patch('abonnement.flutterwave_service.PaymentAttempt.objects.filter')
    @patch('abonnement.flutterwave_service._flutterwave_request')
    def test_flutterwave_server_verifies_before_shared_activation(self, request, filter_payment, activate):
        payment = FakePayment()
        payment.plan_type = 'daily'
        payment.tx_ref = 'flw-test-ref'
        payment.amount = Decimal('1.49')
        filter_payment.return_value.first.return_value = payment
        request.return_value = {'status': 'success', 'data': {
            'status': 'successful', 'tx_ref': payment.tx_ref, 'currency': 'USD', 'amount': '1.49',
        }}
        activate.return_value = SimpleNamespace(
            provider_transaction_id='12345', subscription_id=23,
            plan_type='daily', provider='flutterwave',
        )
        confirmed = confirm_flutterwave_payment(user=self.user, tx_ref=payment.tx_ref, transaction_id='12345')
        self.assertEqual(confirmed.provider_transaction_id, '12345')
        self.assertEqual(activate.call_args.kwargs['provider'], 'flutterwave')
