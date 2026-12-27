"""One budget plan per season (1/3): the blocks get a season, and a code unique within it."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("finance", "0007_expense_is_voided_expense_void_reason_and_more"),
        ("task_management", "0010_work_order_status_without_planning"),
    ]

    operations = [
        migrations.AddField(
            model_name="budgetblock",
            name="season",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="budget_blocks",
                to="task_management.season",
                verbose_name="season",
            ),
        ),
        migrations.AlterField(
            model_name="budgetblock",
            name="code",
            field=models.SlugField(verbose_name="code"),
        ),
        migrations.AddConstraint(
            model_name="budgetblock",
            constraint=models.UniqueConstraint(fields=("season", "code"), name="uq_budget_block_season_code"),
        ),
    ]
