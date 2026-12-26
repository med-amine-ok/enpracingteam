import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('equipment', '0007_equipmentloan_return_asked_at'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        # Empty at first: 0009 gives each item its own, 0010 then makes it required and unique.
        migrations.AddField(
            model_name='equipment',
            name='scan_id',
            field=models.CharField(editable=False, max_length=12, null=True, verbose_name='label identifier'),
        ),
        migrations.AddField(
            model_name='equipment',
            name='serial_number',
            field=models.CharField(blank=True, default='', max_length=150, verbose_name='serial number'),
        ),
        migrations.AddField(
            model_name='equipment',
            name='condition',
            field=models.CharField(blank=True, choices=[('new', 'New'), ('good', 'Good'), ('worn', 'Worn'), ('damaged', 'Damaged')], default='', max_length=20, verbose_name='condition'),
        ),
        migrations.AlterField(
            model_name='equipment',
            name='status',
            field=models.CharField(choices=[('available', 'Available'), ('borrowed', 'Borrowed'), ('maintenance', 'Maintenance'), ('out_of_service', 'Out of service'), ('retired', 'Retired')], default='available', max_length=20, verbose_name='status'),
        ),
        migrations.CreateModel(
            name='EquipmentEvent',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('kind', models.CharField(choices=[('created', 'Added'), ('edited', 'Edited'), ('moved', 'Moved'), ('borrowed', 'Borrowed'), ('returned', 'Returned'), ('damaged', 'Damaged'), ('maintenance', 'Maintenance done'), ('status', 'Status changed'), ('retired', 'Retired'), ('restored', 'Brought back')], max_length=20, verbose_name='kind')),
                ('at', models.DateTimeField(default=django.utils.timezone.now, verbose_name='date')),
                ('data', models.JSONField(blank=True, default=dict, verbose_name='details')),
                ('note', models.TextField(blank=True, help_text='Shown to the equipment managers only.', verbose_name='note')),
                ('actor', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='+', to=settings.AUTH_USER_MODEL, verbose_name='by')),
                ('equipment', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='events', to='equipment.equipment', verbose_name='equipment')),
                ('member', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='+', to=settings.AUTH_USER_MODEL, verbose_name='borrower')),
            ],
            options={
                'verbose_name': 'equipment event',
                'verbose_name_plural': 'equipment history',
                'ordering': ['-at', '-id'],
                'indexes': [models.Index(fields=['equipment', '-at'], name='idx_equipment_event')],
            },
        ),
    ]
