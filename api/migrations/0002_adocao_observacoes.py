from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("api", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="adocao",
            name="observacoes",
            field=models.TextField(blank=True),
        ),
    ]
