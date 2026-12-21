from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('abonnement', '0005_profile_is_suspended')]

    operations = [
        migrations.AddField(
            model_name='profile',
            name='account_password_hash',
            field=models.CharField(blank=True, max_length=128),
        ),
    ]
