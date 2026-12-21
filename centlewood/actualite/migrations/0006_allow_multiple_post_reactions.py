from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('actualite', '0005_comment_parent'),
    ]

    operations = [
        migrations.AlterUniqueTogether(
            name='like',
            unique_together=set(),
        ),
    ]
