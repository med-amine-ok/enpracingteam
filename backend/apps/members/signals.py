import threading

from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .models import Member, Membership, Role
from .services import GroupSyncService, sync_executive_bureau

_syncing = threading.local()


@receiver(post_save, sender=Member)
def member_created(sender, instance, created, **kwargs):
    """
    Ensure every newly created member (including API-created members with code=None)
    immediately receives their baseline Django Group ('Members') without clobbering
    explicit is_staff/is_superuser flags passed at creation time.
    """
    if not created or getattr(_syncing, "active", False):
        return
    _syncing.active = True
    try:
        GroupSyncService.sync_member(instance.pk, sync_staff=False)
    finally:
        _syncing.active = False


@receiver([post_save, post_delete], sender=Membership)
def membership_changed(sender, instance, **kwargs):
    # Guard against recursion: sync_executive_bureau() itself creates/updates
    # Memberships, which would re-trigger this signal.
    if getattr(_syncing, "active", False):
        return
    _syncing.active = True
    try:
        sync_executive_bureau()
        GroupSyncService.sync_member(instance.member_id, sync_staff=True)
    finally:
        _syncing.active = False


@receiver(post_save, sender=Role)
def role_changed(sender, instance, **kwargs):
    if getattr(_syncing, "active", False):
        return
    _syncing.active = True
    try:
        sync_executive_bureau()
        affected_ids = list(
            Membership.objects.filter(role_id=instance.pk, end_date__isnull=True)
            .values_list("member_id", flat=True)
            .distinct()
        )
        if affected_ids:
            GroupSyncService.sync_members(affected_ids, sync_staff=True)
    finally:
        _syncing.active = False
