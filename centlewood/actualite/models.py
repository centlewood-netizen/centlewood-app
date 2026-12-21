from django.conf import settings
from django.db import models
from django.utils import timezone


class Post(models.Model):
    title = models.CharField(max_length=200, blank=True)
    content = models.TextField()
    image = models.ImageField(upload_to='posts/', blank=True, null=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title or f'Publication {self.pk}'


class Comment(models.Model):
    content = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    author_profile = models.ForeignKey(
        'abonnement.Profile',
        related_name='news_comments',
        on_delete=models.CASCADE,
        blank=True,
        null=True,
    )
    post = models.ForeignKey(Post, related_name='comments', on_delete=models.CASCADE)
    parent = models.ForeignKey(
        'self',
        related_name='replies',
        on_delete=models.CASCADE,
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f'Commentaire de {self.author}'


class CommentLike(models.Model):
    created_at = models.DateTimeField(default=timezone.now)
    comment = models.ForeignKey(
        Comment,
        related_name='likes',
        on_delete=models.CASCADE,
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name='news_comment_likes',
        on_delete=models.CASCADE,
    )
    profile = models.ForeignKey(
        'abonnement.Profile',
        related_name='news_comment_likes',
        on_delete=models.CASCADE,
        blank=True,
        null=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['comment', 'user'],
                condition=models.Q(profile__isnull=True),
                name='uniq_comment_owner_like',
            ),
            models.UniqueConstraint(
                fields=['comment', 'profile'],
                condition=models.Q(profile__isnull=False),
                name='uniq_comment_profile_like',
            ),
        ]

    def __str__(self):
        return f'J’aime — {self.user}'


class Like(models.Model):
    created_at = models.DateTimeField(default=timezone.now)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name='actualite_likes',
        on_delete=models.CASCADE,
    )
    post = models.ForeignKey(Post, related_name='likes', on_delete=models.CASCADE)
    profile = models.ForeignKey(
        'abonnement.Profile',
        related_name='news_post_likes',
        on_delete=models.CASCADE,
        blank=True,
        null=True,
    )
    emoji = models.CharField(max_length=8, default='👍')

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['post', 'user'],
                condition=models.Q(profile__isnull=True),
                name='uniq_post_owner_reaction',
            ),
            models.UniqueConstraint(
                fields=['post', 'profile'],
                condition=models.Q(profile__isnull=False),
                name='uniq_post_profile_reaction',
            ),
        ]

    def __str__(self):
        return f'{self.emoji} — {self.user}'
