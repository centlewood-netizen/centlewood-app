from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('abonnement', '0007_subscription_selection_required')]

    operations = [
        migrations.AddField(
            model_name='profile',
            name='avatar_image',
            field=models.ImageField(blank=True, null=True, upload_to='profiles/members/'),
        ),
    ]
