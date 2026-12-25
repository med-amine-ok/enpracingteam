"""The months already published were scored on tasks; those published from now on, on deliverables."""

from django.db import migrations, models

CHOICES = [("tasks", "Tasks"), ("deliverables", "Deliverables")]


class Migration(migrations.Migration):
    dependencies = [("ranking", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="rankingpublication",
            name="basis",
            field=models.CharField(choices=CHOICES, default="tasks", max_length=20, verbose_name="work scored"),
        ),
        migrations.AlterField(
            model_name="rankingpublication",
            name="basis",
            field=models.CharField(choices=CHOICES, default="deliverables", max_length=20, verbose_name="work scored"),
        ),
    ]
