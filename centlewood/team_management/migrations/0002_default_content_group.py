from django.db import migrations


GROUP_NAME = 'Créateurs de contenu'
CONTENT_MODELS = (
    ('films', 'film', 'film'),
    ('films', 'trailer', 'trailer'),
    ('films', 'filmpart', 'partie de film'),
    ('series', 'serie', 'série'),
    ('series', 'saison', 'saison'),
    ('series', 'episode', 'épisode'),
    ('tendances', 'tendance', 'tendance'),
    ('tendances', 'tendancesaison', 'saison de tendance'),
    ('tendances', 'tendanceepisode', 'épisode de tendance'),
    ('tendances', 'tendancetrailer', 'trailer tendance'),
    ('actualite', 'post', 'actualité'),
)


def create_default_content_group(apps, schema_editor):
    ContentType = apps.get_model('contenttypes', 'ContentType')
    Group = apps.get_model('auth', 'Group')
    Permission = apps.get_model('auth', 'Permission')
    database = schema_editor.connection.alias

    group, _ = Group.objects.using(database).get_or_create(name=GROUP_NAME)
    permissions = []
    for app_label, model_name, display_name in CONTENT_MODELS:
        content_type, _ = ContentType.objects.using(database).get_or_create(
            app_label=app_label,
            model=model_name,
        )
        for action in ('add', 'view'):
            permission, _ = Permission.objects.using(database).get_or_create(
                content_type=content_type,
                codename=f'{action}_{model_name}',
                defaults={'name': f'Can {action} {display_name}'},
            )
            permissions.append(permission)

    group.permissions.add(*permissions)


class Migration(migrations.Migration):

    dependencies = [
        ('team_management', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(
            create_default_content_group,
            migrations.RunPython.noop,
        ),
    ]
