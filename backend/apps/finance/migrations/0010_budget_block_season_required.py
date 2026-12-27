"""One budget plan per season (3/3): every block has its season."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("finance", "0009_existing_plan_to_its_season")]

    operations = [
        migrations.AlterField(
            model_name="budgetblock",
            name="season",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="budget_blocks",
                to="task_management.season",
                verbose_name="season",
            ),
        ),
    ]
