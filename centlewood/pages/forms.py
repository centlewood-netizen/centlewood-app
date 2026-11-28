from django import forms
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _


class ContactForm(forms.Form):
    name = forms.CharField(
        label=_("Votre nom"),
        max_length=100,
        widget=forms.TextInput(attrs={
            'autocomplete': 'name',
            'class': 'contact-input',
        }),
    )
    email = forms.EmailField(
        label=_("Votre adresse e-mail"),
        widget=forms.EmailInput(attrs={
            'autocomplete': 'email',
            'class': 'contact-input',
        }),
    )
    subject = forms.CharField(
        label=_("Objet"),
        max_length=150,
        widget=forms.TextInput(attrs={'class': 'contact-input'}),
    )
    message = forms.CharField(
        label=_("Votre message"),
        max_length=5000,
        widget=forms.Textarea(attrs={
            'class': 'contact-input contact-textarea',
            'rows': 7,
        }),
    )

    def clean_subject(self):
        subject = self.cleaned_data['subject']
        if '\r' in subject or '\n' in subject:
            raise ValidationError(_("L’objet ne peut pas contenir de saut de ligne."))
        return subject
