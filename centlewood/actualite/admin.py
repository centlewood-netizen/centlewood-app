from django.contrib import admin
from modeltranslation.admin import TranslationAdmin
from .models import Post

@admin.register(Post)
class PostAdmin(TranslationAdmin):
    fields = ('title_fr', 'content_fr', 'image', 'created_at', 'author')
    list_display = ('title', 'author', 'created_at', 'updated_at')
    list_filter = ('created_at', 'author')
    search_fields = ('title', 'content', 'author__username')