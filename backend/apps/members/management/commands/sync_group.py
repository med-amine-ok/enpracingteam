from django.core.management.base import BaseCommand
from django.db import transaction

from apps.members.models import Member
from apps.members.services import (  # noqa: F401 — re-exported for seed_task_management compatibility
    GROUP_PERMISSIONS,
    OPERATIONAL_GROUPS,
    PREDEFINED_PERMISSION_GROUPS,
    RANKING_GROUPS,
    ROLE_TYPE_TO_GROUP,
    GroupSyncService,
)


class Command(BaseCommand):
    help = "Create/update the 7 predefined Django groups and sync ALL member group memberships (safe to re-run)."

    @transaction.atomic
    def handle(self, *args, **options):
        groups, report = GroupSyncService.sync_group_permissions()
        for name, created, count, missing in report:
            if missing:
                self.stdout.write(
                    self.style.WARNING(
                        f"  warning: group '{name}' missing permissions: {', '.join(missing)}"
                    )
                )
            self.stdout.write(f"  {'created' if created else 'ok'}: group '{name}' ({count} perms)")

        changes = GroupSyncService.sync_all_members(sync_staff=True, groups=groups)
        if changes:
            member_map = {
                m.pk: str(m)
                for m in Member.objects.filter(pk__in=[mid for mid, _, _ in changes])
            }
            for mid, op_group, rk_groups in changes:
                rk_suffix = f" + [{', '.join(rk_groups)}]" if rk_groups else ""
                self.stdout.write(f"  {member_map.get(mid, mid)} -> {op_group}{rk_suffix}")

        self.stdout.write(self.style.SUCCESS("Done syncing groups."))
