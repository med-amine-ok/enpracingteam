from django.core.management.base import BaseCommand
from django.db import transaction

from apps.subsystems.models import STANDARD_STEPS, LifecycleStep

# Reference data: every subsystem starts from these 7 standard steps (customizable per subsystem).
# The list (French names, translations, validation gate) lives in apps/subsystems/models.py, STANDARD_STEPS.


class Command(BaseCommand):
    help = "Create or update the standard global lifecycle steps (safe to re-run)."

    @transaction.atomic
    def handle(self, *args, **options):
        for order, (name, _translated, requires_validation) in enumerate(STANDARD_STEPS, start=1):
            step, created = LifecycleStep.objects.update_or_create(
                project=None,
                step_order=order,
                defaults={
                    "name": name,
                    "requires_validation": requires_validation,
                    "is_validation_step": requires_validation,
                    "is_system_seeded": True,
                },
            )
            self.stdout.write(f"  {'created' if created else 'up to date'}: {step}")
        self.stdout.write(f"Done. {len(STANDARD_STEPS)} lifecycle steps.")
