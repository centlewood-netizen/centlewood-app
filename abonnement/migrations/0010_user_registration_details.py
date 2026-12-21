from django.apps import apps as live_apps
from django.db import migrations


def _update_user_fields(schema_editor, remove=False):
    User = live_apps.get_model('users', 'CustomUser')
    table_name = User._meta.db_table
    table_names = {
        name.lower()
        for name in schema_editor.connection.introspection.table_names()
    }
    if table_name.lower() not in table_names:
        return

    with schema_editor.connection.cursor() as cursor:
        columns = {
            column.name
            for column in schema_editor.connection.introspection.get_table_description(
                cursor,
                table_name,
            )
        }

    field_names = ('date_of_birth', 'country_of_origin') if remove else (
        'country_of_origin',
        'date_of_birth',
    )
    for field_name in field_names:
        field = User._meta.get_field(field_name)
        if remove and field.column in columns:
            schema_editor.remove_field(User, field)
        elif not remove and field.column not in columns:
            schema_editor.add_field(User, field)


def add_user_registration_fields(apps, schema_editor):
    _update_user_fields(schema_editor)


def remove_user_registration_fields(apps, schema_editor):
    _update_user_fields(schema_editor, remove=True)


class Migration(migrations.Migration):
    dependencies = [
        ('abonnement', '0009_profile_media_state'),
    ]

    operations = [
        migrations.RunPython(
            add_user_registration_fields,
            remove_user_registration_fields,
        ),
    ]
