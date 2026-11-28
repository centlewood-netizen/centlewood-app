from modeltranslation.translator import TranslationOptions, register

from .models import Comment, Post


@register(Post)
class PostTranslationOptions(TranslationOptions):
    fields = ('title', 'content')


@register(Comment)
class CommentTranslationOptions(TranslationOptions):
    fields = ('content',)
