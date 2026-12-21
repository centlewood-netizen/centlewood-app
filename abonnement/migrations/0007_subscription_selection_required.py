from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('abonnement', '0006_profile_account_password_hash')]

    operations = [
        migrations.AddField(
            model_name='subscription',
            name='selection_required',
            field=models.BooleanField(default=False),
        ),
    ]
