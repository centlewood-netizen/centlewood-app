from django.db import migrations, models
from django.db.models import Count


def keep_latest_reaction_per_user(apps, schema_editor):
    Like = apps.get_model('actualite', 'Like')
    using = schema_editor.connection.alias
    duplicate_groups = (
        Like.objects.using(using)
        .values('post_id', 'user_id')
        .annotate(reaction_count=Count('pk'))
        .filter(reaction_count__gt=1)
        .iterator()
    )

    for group in duplicate_groups:
        reactions = Like.objects.using(using).filter(
            post_id=group['post_id'],
            user_id=group['user_id'],
        )
        latest_id = (
            reactions.order_by('-created_at', '-pk')
            .values_list('pk', flat=True)
            .first()
        )
        reactions.exclude(pk=latest_id).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('actualite', '0006_allow_multiple_post_reactions'),
    ]

    operations = [
        migrations.RunPython(
            keep_latest_reaction_per_user,
            migrations.RunPython.noop,
        ),
        migrations.AlterUniqueTogether(
            name='like',
            unique_together={('post', 'user')},
        ),
    ]
