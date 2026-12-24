import threading

from django.db.models import F
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from .models import Member, Membership, OrgUnit, Role
from .services import GroupSyncService, revoke_all_user_sessions, sync_executive_bureau

_syncing = threading.local()


@receiver(pre_save, sender=Member)
def member_pre_save(sender, instance, **kwargs):
    """Capture prior `is_active` so deactivation immediately revokes all JWTs & sessions (SEC-H01)."""
    if instance.pk is None:
        instance._was_active = True
        return
    instance._was_active = (
        Member.objects.filter(pk=instance.pk).values_list("is_active", flat=True).first()
    )


@receiver(post_save, sender=Member)
def member_created_or_deactivated(sender, instance, created, **kwargs):
    """
    - On creation: ensure every newly created member immediately receives baseline 'Members' group.
    - On deactivation (`is_active: True -> False`): immediately blacklist all JWTs & clear sessions.
    """
    if getattr(_syncing, "active", False):
        return
    _syncing.active = True
    try:
        if created:
            GroupSyncService.sync_member(instance.pk, sync_staff=False)
        elif getattr(instance, "_was_active", True) and not instance.is_active:
            revoke_all_user_sessions(instance)
    finally:
        _syncing.active = False


@receiver(pre_save, sender=Membership)
def membership_pre_save(sender, instance, **kwargs):
    """Capture prior membership attributes before save so revoking, ending, or reassigning
    a Membership immediately updates groups and revokes active JWTs (SEC-H01 / SEC-H02)."""
    if instance.pk is None:
        instance._previous_member_id = None
        instance._previous_role_id = None
        instance._previous_org_unit_id = None
        instance._previous_end_date = None
        return
    prev = (
        Membership.objects.filter(pk=instance.pk)
        .values_list("member_id", "role_id", "org_unit_id", "end_date")
        .first()
    )
    if prev is None:
        instance._previous_member_id = None
        instance._previous_role_id = None
        instance._previous_org_unit_id = None
        instance._previous_end_date = None
    else:
        (
            instance._previous_member_id,
            instance._previous_role_id,
            instance._previous_org_unit_id,
            instance._previous_end_date,
        ) = prev


@receiver([post_save, post_delete], sender=Membership)
def membership_changed(sender, instance, **kwargs):
    # Guard against recursion: sync_executive_bureau() itself creates/updates
    # Memberships, which would re-trigger this signal.
    if getattr(_syncing, "active", False):
        return
    _syncing.active = True
    try:
        sync_executive_bureau()
        member_ids = [instance.member_id]
        prev_id = getattr(instance, "_previous_member_id", None)
        if prev_id is not None and prev_id != instance.member_id:
            member_ids.append(prev_id)
        GroupSyncService.sync_members(member_ids, sync_staff=True)

        # Immediately invalidate existing JWT access tokens when a membership is deleted,
        # ended, reassigned to another member, or has its role/org_unit changed.
        is_deleted = "created" not in kwargs
        created = kwargs.get("created", False)
        revoked_ids = set()
        if is_deleted:
            revoked_ids.add(instance.member_id)
        elif not created:
            if prev_id is not None and prev_id != instance.member_id:
                revoked_ids.add(prev_id)
                revoked_ids.add(instance.member_id)
            elif (
                (getattr(instance, "_previous_end_date", None) is None and instance.end_date is not None)
                or getattr(instance, "_previous_role_id", None) != instance.role_id
                or getattr(instance, "_previous_org_unit_id", None) != instance.org_unit_id
            ):
                revoked_ids.add(instance.member_id)
        if revoked_ids:
            Member.objects.filter(pk__in=revoked_ids).update(token_version=F("token_version") + 1)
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


@receiver(post_save, sender=OrgUnit)
def org_unit_changed(sender, instance, created, **kwargs):
    """If an OrgUnit is deactivated/reactivated or moved, immediately resync affected members' groups."""
    if created or getattr(_syncing, "active", False):
        return
    _syncing.active = True
    try:
        affected_ids = list(
            Membership.objects.filter(org_unit_id=instance.pk, end_date__isnull=True)
            .values_list("member_id", flat=True)
            .distinct()
        )
        if affected_ids:
            GroupSyncService.sync_members(affected_ids, sync_staff=True)
    finally:
        _syncing.active = False

