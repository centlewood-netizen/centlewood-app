import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('abonnement', '0008_profile_avatar_image'),
        ('actualite', '0007_one_reaction_per_user'),
    ]

    operations = [
        migrations.AddField(
            model_name='comment',
            name='author_profile',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name='news_comments',
                to='abonnement.profile',
            ),
        ),
        migrations.AddField(
            model_name='commentlike',
            name='profile',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name='news_comment_likes',
                to='abonnement.profile',
            ),
        ),
        migrations.AddField(
            model_name='like',
            name='profile',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name='news_post_likes',
                to='abonnement.profile',
            ),
        ),
        migrations.AlterUniqueTogether(
            name='commentlike',
            unique_together=set(),
        ),
        migrations.AlterUniqueTogether(
            name='like',
            unique_together=set(),
        ),
        migrations.AddConstraint(
            model_name='commentlike',
            constraint=models.UniqueConstraint(
                condition=models.Q(('profile__isnull', True)),
                fields=('comment', 'user'),
                name='uniq_comment_owner_like',
            ),
        ),
        migrations.AddConstraint(
            model_name='commentlike',
            constraint=models.UniqueConstraint(
                condition=models.Q(('profile__isnull', False)),
                fields=('comment', 'profile'),
                name='uniq_comment_profile_like',
            ),
        ),
        migrations.AddConstraint(
            model_name='like',
            constraint=models.UniqueConstraint(
                condition=models.Q(('profile__isnull', True)),
                fields=('post', 'user'),
                name='uniq_post_owner_reaction',
            ),
        ),
        migrations.AddConstraint(
            model_name='like',
            constraint=models.UniqueConstraint(
                condition=models.Q(('profile__isnull', False)),
                fields=('post', 'profile'),
                name='uniq_post_profile_reaction',
            ),
        ),
    ]
