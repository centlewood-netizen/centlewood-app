from allauth.socialaccount.adapter import DefaultSocialAccountAdapter


class SocialAccountAdapter(DefaultSocialAccountAdapter):
    def is_open_for_signup(self, request, sociallogin):
        return bool(request.session.get('google_signup_terms_accepted'))

    def save_user(self, request, sociallogin, form=None):
        user = super().save_user(request, sociallogin, form)
        user.accept_terms = True
        user.google_account = True
        user.save(update_fields=('accept_terms', 'google_account'))
        request.session.pop('google_signup_terms_accepted', None)
        return user
