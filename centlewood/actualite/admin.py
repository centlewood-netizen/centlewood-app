from django.contrib import admin
from modeltranslation.admin import TranslationAdmin
from .models import Post, Comment, Like

@admin.register(Post)
class PostAdmin(TranslationAdmin):
    list_display = ('title', 'author', 'created_at', 'updated_at')
    list_filter = ('created_at', 'author')
    search_fields = ('title', 'content', 'author__username')

@admin.register(Comment)
class CommentAdmin(TranslationAdmin):
    list_display = ('post', 'author', 'created_at')
    list_filter = ('created_at', 'author')
    search_fields = ('content', 'author__username', 'post__title')

@admin.register(Like)
class LikeAdmin(admin.ModelAdmin):
    list_display = ('post', 'user', 'created_at')
    list_filter = ('created_at', 'user')
    search_fields = ('user__username', 'post__title')