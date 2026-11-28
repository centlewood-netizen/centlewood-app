from django.contrib.auth.forms import UserCreationForm
from django import forms
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from .models import CustomUser


class CustomUserCreationForm(UserCreationForm):
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(
            attrs={
                'class': 'form-control',
                'placeholder': _('Votre adresse email'),
            }
        ),
        label=_("Email"),
    )

    accept_terms = forms.BooleanField(
        required=True,
        label=_("J'accepte les Conditions d'utilisation"),
        error_messages={
            'required': _("Vous devez accepter les conditions d'utilisation pour créer un compte."),
        },
        widget=forms.CheckboxInput(attrs={'class': 'form-checkbox'}),
    )

    class Meta(UserCreationForm.Meta):
        model = CustomUser
        fields = (
            "username",
            "email",
            "accept_terms",
            "password1",
            "password2",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Personnalisation des champs existants
        self.fields["username"].widget.attrs.update(
            {"class": "form-control", "placeholder": _("Nom d'utilisateur")}
        )
        self.fields["password1"].widget.attrs.update(
            {"class": "form-control", "placeholder": _("Mot de passe")}
        )
        self.fields["password2"].widget.attrs.update(
            {"class": "form-control", "placeholder": _("Confirmation du mot de passe")}
        )
        self.fields["accept_terms"].widget.attrs.update(
            {"class": "form-checkbox", "id": "id_accept_terms"}
        )

    def clean_email(self):
        email = self.cleaned_data.get("email")
        if email and CustomUser.objects.filter(email__iexact=email).exists():
            raise ValidationError(_("Un utilisateur avec cet email existe déjà."))
        return email

    def clean_username(self):
        username = self.cleaned_data.get("username")
        if username and CustomUser.objects.filter(username__iexact=username).exists():
            raise ValidationError(_("Un utilisateur avec ce nom d'utilisateur existe déjà."))
        return username

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.accept_terms = self.cleaned_data.get("accept_terms", False)
        if commit:
            user.save()
        return user
