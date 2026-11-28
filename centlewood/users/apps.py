from django.apps import AppConfig


class UsersConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'centlewood.users'

    def ready(self):
        from django.conf.locale import LANG_INFO

        LANG_INFO.setdefault('rn', {
            'bidi': False,
            'code': 'rn',
            'name': 'Kirundi',
            'name_local': 'Ikirundi',
        })
