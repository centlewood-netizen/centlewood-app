import smtplib
from unittest.mock import patch

from django.core import mail
from django.test import SimpleTestCase, override_settings
from django.urls import reverse


@override_settings(
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    CONTACT_EMAIL='centlewood@gmail.com',
    DEFAULT_FROM_EMAIL='centlewood@gmail.com',
)
class ContactPageTests(SimpleTestCase):
    def setUp(self):
        self.url = reverse('pages:contact')

    def test_contact_form_sends_message_to_support_email(self):
        response = self.client.post(self.url, {
            'name': 'Alex Example',
            'email': 'alex@example.com',
            'subject': 'Lecture vidéo',
            'message': 'La lecture ne démarre pas.',
        })

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['contact_sent'])
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['centlewood@gmail.com'])
        self.assertEqual(mail.outbox[0].reply_to, ['alex@example.com'])
        self.assertIn('La lecture ne démarre pas.', mail.outbox[0].body)

    def test_invalid_email_does_not_send_message(self):
        response = self.client.post(self.url, {
            'name': 'Alex Example',
            'email': 'not-an-email',
            'subject': 'Question',
            'message': 'Bonjour.',
        })

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context['contact_sent'])
        self.assertFalse(mail.outbox)
        self.assertIn('email', response.context['contact_form'].errors)

    @patch(
        'centlewood.pages.views.EmailMessage.send',
        side_effect=smtplib.SMTPAuthenticationError(535, b'Authentication failed'),
    )
    def test_smtp_failure_offers_prefilled_email_fallback(self, send):
        response = self.client.post(self.url, {
            'name': 'Alex Example',
            'email': 'alex@example.com',
            'subject': 'Question',
            'message': 'Bonjour, pouvez-vous m’aider ?',
        })

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['contact_error'])
        self.assertIn(
            'mailto:centlewood@gmail.com?subject=',
            response.content.decode(),
        )
        self.assertFalse(response.context['contact_sent'])
