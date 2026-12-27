from django.db import migrations
from django.utils import timezone
from django.utils.crypto import get_random_string

LETTERS = 'abcdefghjkmnpqrstuvwxyz23456789'  # as SCAN_ID_LETTERS of the models


def fill(apps, schema_editor):
    """Each item gets its label identifier, and a history from what is already recorded: its creation, its loans,
    its maintenance. Nothing recorded is changed."""
    Equipment = apps.get_model('equipment', 'Equipment')
    Event = apps.get_model('equipment', 'EquipmentEvent')
    taken = set(Equipment.objects.exclude(scan_id=None).values_list('scan_id', flat=True))
    for item in Equipment.objects.filter(scan_id=None):
        while (scan_id := get_random_string(12, LETTERS)) in taken:
            pass
        taken.add(scan_id)
        Equipment.objects.filter(pk=item.pk).update(scan_id=scan_id)
        events = [Event(equipment=item, kind='created', at=item.created_at)]
        for loan in item.loans.filter(status__in=('out', 'returned')):
            events.append(Event(
                equipment=item, kind='borrowed', at=loan.decided_at or loan.requested_at, actor_id=loan.decided_by_id,
                member_id=loan.borrower_id, data={'due_date': loan.due_date.isoformat()},
            ))
            if loan.returned_at is None:
                continue
            back = {
                'equipment': item, 'at': loan.returned_at, 'actor_id': loan.received_by_id,
                'member_id': loan.borrower_id, 'note': loan.return_note,
            }
            events.append(Event(kind='returned', data={'condition': loan.return_condition or 'good'}, **back))
            if loan.return_condition == 'damaged':
                events.append(Event(kind='damaged', **back))
        for work in item.maintenance_logs.all():
            events.append(Event(
                equipment=item, kind='maintenance', at=work.performed_at, actor_id=work.performed_by_id,
                data={'work': work.description, 'date': timezone.localdate(work.performed_at).isoformat()},
            ))
        Event.objects.bulk_create(sorted(events, key=lambda event: event.at))


class Migration(migrations.Migration):

    dependencies = [
        ('equipment', '0008_history_and_labels'),
    ]

    operations = [
        migrations.RunPython(fill, migrations.RunPython.noop),
    ]
