from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('abonnement', '0003_paymentattempt')]

    operations = [
        migrations.AlterField(
            model_name='paymentattempt',
            name='provider',
            field=models.CharField(
                choices=[
                    ('card', 'Carte (simulation)'),
                    ('paypal', 'PayPal Sandbox'),
                    ('lumicash_mock', 'Lumicash (simulation)'),
                    ('flutterwave', 'Flutterwave Test'),
                ],
                default='flutterwave',
                max_length=20,
            ),
        ),
    ]
