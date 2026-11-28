from django.contrib import admin

from .models import UserList


@admin.register(UserList)
class UserListAdmin(admin.ModelAdmin):
    list_display = ('utilisateur', 'film', 'serie', 'tendance', 'trailer', 'date_ajout')
    list_filter = ('date_ajout',)
    search_fields = (
        'utilisateur__username',
        'utilisateur__email',
        'film__titre',
        'serie__titre',
        'tendance__titre',
        'trailer__titre',
    )
    date_hierarchy = 'date_ajout'
    readonly_fields = ('date_ajout',)
