from django import forms
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import Group
from django.utils.translation import gettext_lazy as _

from .models import CustomUser


class GroupMemberField(forms.ModelMultipleChoiceField):
    def label_from_instance(self, user):
        return f'{user.get_username()} ({user.email})'


class GroupAdminForm(forms.ModelForm):
    members = GroupMemberField(
        queryset=get_user_model()._default_manager.none(),
        required=False,
        label=_('Utilisateurs de cette équipe'),
        help_text=_(
            'Seuls les comptes utilisateurs sont proposés ; les profils secondaires '
            'ne sont pas des comptes de connexion.'
        ),
    )

    class Meta:
        model = Group
        fields = ('name', 'permissions')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        user_model = get_user_model()
        self.fields['members'].queryset = user_model._default_manager.order_by(
            'username',
            'email',
        )
        if self.instance.pk:
            self.fields['members'].initial = self.instance.user_set.all()


class GroupAdmin(admin.ModelAdmin):
    form = GroupAdminForm
    fieldsets = ((None, {'fields': ('name', 'members', 'permissions')}),)
    filter_horizontal = ('permissions',)
    list_display = ('name', 'member_count')

    @admin.display(description=_('Utilisateurs'))
    def member_count(self, group):
        return group.user_set.count()

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        form.instance.user_set.set(form.cleaned_data['members'])


class CustomUserAdmin(UserAdmin):
    add_fieldsets = UserAdmin.add_fieldsets + (
        (_('Compte de gestion'), {'fields': ('email', 'is_staff', 'groups')}),
    )
    fieldsets = UserAdmin.fieldsets + (
        (_('Informations du compte'), {
            'fields': ('profile_picture', 'accept_terms', 'google_account'),
        }),
    )


if Group in admin.site._registry:
    admin.site.unregister(Group)
admin.site.register(Group, GroupAdmin)
admin.site.register(CustomUser, CustomUserAdmin)
