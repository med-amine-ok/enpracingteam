from django.db import migrations, models

import apps.equipment.models


class Migration(migrations.Migration):

    dependencies = [
        ('equipment', '0009_fill_history_and_labels'),
    ]

    operations = [
        migrations.AlterField(
            model_name='equipment',
            name='scan_id',
            field=models.CharField(default=apps.equipment.models.new_scan_id, editable=False, max_length=12, unique=True, verbose_name='label identifier'),
        ),
    ]
