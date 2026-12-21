from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('abonnement', '0004_paymentattempt_lumicash_provider')]

    operations = [
        migrations.AddField(
            model_name='profile',
            name='is_suspended',
            field=models.BooleanField(default=False),
        ),
    ]
