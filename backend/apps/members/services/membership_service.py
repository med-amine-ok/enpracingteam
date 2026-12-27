from __future__ import annotations

from datetime import date

from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.translation import gettext as _
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.members.access import allowed_scopes_for, is_ranking_role
from apps.members.models import Member, MemberLevel, MemberRoleType, Membership, OrgUnit, OrgUnitType, Role
from apps.members.rules import charter_problems


class MembershipService:
    """
    Domain service for multi-unit Member <-> OrgUnit memberships.

    Core invariants:
      - A member may hold simultaneous active memberships across multiple OrgUnits.
      - Adding a member to an additional OrgUnit NEVER silently overwrites their
        existing `is_primary=True` membership unless `replace_primary=True` is passed.
      - Charter Art. 13 and Art. 14 rules are enforced on every create and update.
      - `member` is immutable on update (prevents SEC-11 membership transfer).
      - Historical memberships are soft-ended (`end_date` set, `is_primary=False`)
        rather than hard-deleted.
    """

    @classmethod
    def create(cls, actor, data: dict) -> Membership:
        payload = dict(data)
        replace_primary = bool(payload.pop("replace_primary", False))
        if payload.get("is_primary") is None:
            payload.pop("is_primary", None)

        member: Member | None = payload.get("member")
        org_unit: OrgUnit | None = payload.get("org_unit")
        role: Role | None = payload.get("role")
        start_date = payload.get("start_date") or timezone.localdate()
        end_date = payload.get("end_date")
        payload["start_date"] = start_date

        errors: dict[str, str] = {}
        if member is None:
            errors["member_id"] = _("member_id is required.")
        elif not member.is_active:
            errors["member_id"] = _("Selected member account is inactive.")
        if org_unit is None:
            errors["org_unit_id"] = _("org_unit_id is required.")
        elif not org_unit.is_active:
            errors["org_unit_id"] = _("Selected organizational unit is inactive.")
        if role is None:
            errors["role_id"] = _("role_id is required.")
        if start_date and end_date and end_date < start_date:
            errors["end_date"] = _("End date cannot be earlier than start date.")

        if errors:
            raise ValidationError(errors)

        # SEC-02 / SEC-H04: non-superusers cannot mutate a Superuser's memberships.
        if member.is_superuser and not getattr(actor, "is_superuser", False):
            raise PermissionDenied(_("Only a superuser may manage memberships of a superuser."))

        # SEC-C09 / Option B: only Superusers may assign confidential Lane-2 Ranking Governance roles.
        if is_ranking_role(role) and not getattr(actor, "is_superuser", False):
            raise PermissionDenied(_("Only a superuser may assign a ranking governance role."))

        # Scope & subsystem integrity (SEC-H04)
        if not is_ranking_role(role) and role.scope not in allowed_scopes_for(org_unit):
            raise ValidationError(
                {"role_id": _("Role scope '%(scope)s' is not allowed in organizational unit '%(unit)s'.") % {
                    "scope": role.scope, "unit": org_unit.name,
                }}
            )

        subsystem = payload.get("subsystem")
        if subsystem is not None:
            if role.role_type != MemberRoleType.MEMBER:
                raise ValidationError({"subsystem": _("Only regular member roles may bind a subsystem.")})
            if subsystem.org_unit_id is not None and subsystem.org_unit_id != org_unit.pk:
                raise ValidationError({"subsystem": _("Selected subsystem does not belong to the chosen org_unit.")})

        if role.is_leadership or is_ranking_role(role):
            payload["member_level"] = None
        elif payload.get("member_level") and payload["member_level"] not in MemberLevel.values:
            raise ValidationError({"member_level": _("Invalid member level.")})

        is_active_row = end_date is None

        if is_active_row and Membership.objects.filter(
            member=member,
            org_unit=org_unit,
            role=role,
            end_date__isnull=True,
        ).exists():
            raise ValidationError(
                {
                    "detail": _(
                        "Member already has an active '%(role)s' membership in '%(unit)s'."
                    )
                    % {"role": role.name, "unit": org_unit.name}
                }
            )

        has_active_primary = Membership.objects.filter(
            member=member,
            is_primary=True,
            end_date__isnull=True,
        ).exists()

        explicit_is_primary = payload.get("is_primary", None)
        if not is_active_row:
            payload["is_primary"] = False
        elif explicit_is_primary is None:
            payload["is_primary"] = not has_active_primary
        elif explicit_is_primary is True and has_active_primary and not replace_primary:
            raise ValidationError(
                {
                    "is_primary": _(
                        "Member already has an active primary membership. "
                        "Leave is_primary=false to preserve it, or pass replace_primary=true to switch."
                    )
                }
            )

        # Validate charter Art. 13 & 14 before writing
        candidate = Membership(**payload)
        problems = charter_problems(candidate)
        if problems:
            raise ValidationError({"org_unit_id": problems})

        try:
            with transaction.atomic():
                if (
                    is_active_row
                    and payload.get("is_primary") is True
                    and has_active_primary
                    and replace_primary
                ):
                    Membership.objects.filter(
                        member=member,
                        is_primary=True,
                        end_date__isnull=True,
                    ).update(is_primary=False)
                membership = Membership.objects.create(**payload)
        except IntegrityError as exc:
            raise ValidationError(
                {"detail": _("Membership violates uniqueness or date constraints.")}
            ) from exc

        return membership

    @classmethod
    def update(cls, actor, membership: Membership, data: dict) -> Membership:
        payload = dict(data)
        replace_primary = bool(payload.pop("replace_primary", False))
        # SEC-11: member is immutable on update
        payload.pop("member", None)
        if payload.get("is_primary") is None:
            payload.pop("is_primary", None)

        new_org_unit = payload.get("org_unit", membership.org_unit)
        new_role = payload.get("role", membership.role)
        new_start = payload.get("start_date", membership.start_date)
        new_end = payload.get("end_date", membership.end_date)
        new_is_primary = payload.get("is_primary", membership.is_primary)

        errors: dict[str, str] = {}
        if "org_unit" in payload and not new_org_unit.is_active:
            errors["org_unit_id"] = _("Selected organizational unit is inactive.")
        if new_start and new_end and new_end < new_start:
            errors["end_date"] = _("End date cannot be earlier than start date.")
        if errors:
            raise ValidationError(errors)

        # SEC-02 / SEC-H04: protect Superuser memberships and confidential ranking roles.
        if membership.member.is_superuser and not getattr(actor, "is_superuser", False):
            raise PermissionDenied(_("Only a superuser may manage memberships of a superuser."))
        if (is_ranking_role(membership.role) or is_ranking_role(new_role)) and not getattr(actor, "is_superuser", False):
            raise PermissionDenied(_("Only a superuser may modify a ranking governance membership."))
        if new_end is None and not membership.member.is_active:
            raise ValidationError({"end_date": _("Cannot reactivate a membership for an inactive member account.")})
        if not is_ranking_role(new_role) and new_role.scope not in allowed_scopes_for(new_org_unit):
            raise ValidationError(
                {"role_id": _("Role scope '%(scope)s' is not allowed in organizational unit '%(unit)s'.") % {
                    "scope": new_role.scope, "unit": new_org_unit.name,
                }}
            )
        new_subsystem = payload.get("subsystem", membership.subsystem)
        if new_subsystem is not None:
            if new_role.role_type != MemberRoleType.MEMBER:
                raise ValidationError({"subsystem": _("Only regular member roles may bind a subsystem.")})
            if new_subsystem.org_unit_id is not None and new_subsystem.org_unit_id != new_org_unit.pk:
                raise ValidationError({"subsystem": _("Selected subsystem does not belong to the chosen org_unit.")})

        is_active_row = new_end is None
        if not is_active_row:
            payload["is_primary"] = False
            new_is_primary = False

        if is_active_row and Membership.objects.filter(
            member_id=membership.member_id,
            org_unit=new_org_unit,
            role=new_role,
            end_date__isnull=True,
        ).exclude(pk=membership.pk).exists():
            raise ValidationError(
                {
                    "detail": _(
                        "Member already has an active '%(role)s' membership in '%(unit)s'."
                    )
                    % {"role": new_role.name, "unit": new_org_unit.name}
                }
            )

        other_primary_exists = Membership.objects.filter(
            member_id=membership.member_id,
            is_primary=True,
            end_date__isnull=True,
        ).exclude(pk=membership.pk).exists()

        if is_active_row and new_is_primary and other_primary_exists and not replace_primary:
            raise ValidationError(
                {
                    "is_primary": _(
                        "Member already has another active primary membership. "
                        "Pass replace_primary=true to switch primary."
                    )
                }
            )

        # Validate charter Art. 13 & 14 against the updated state
        candidate = Membership(
            pk=membership.pk,
            member=membership.member,
            org_unit=new_org_unit,
            role=new_role,
            start_date=new_start,
            end_date=new_end,
            is_primary=new_is_primary,
            charter_exception=payload.get("charter_exception", membership.charter_exception),
        )
        problems = charter_problems(candidate)
        if problems:
            raise ValidationError({"org_unit_id": problems})

        try:
            with transaction.atomic():
                if is_active_row and new_is_primary and other_primary_exists and replace_primary:
                    Membership.objects.filter(
                        member_id=membership.member_id,
                        is_primary=True,
                        end_date__isnull=True,
                    ).exclude(pk=membership.pk).update(is_primary=False)

                for field, value in payload.items():
                    setattr(membership, field, value)
                membership.save()
        except IntegrityError as exc:
            raise ValidationError(
                {"detail": _("Membership update violates uniqueness or date constraints.")}
            ) from exc

        return membership

    @classmethod
    def soft_end(cls, actor, membership: Membership, *, end_date: date | None = None) -> Membership:
        """Soft-end an active membership (preserving full historical audit trail) and promote
        a remaining active membership to primary if the ended one was primary."""
        if membership.member.is_superuser and not getattr(actor, "is_superuser", False):
            raise PermissionDenied(_("Only a superuser may end memberships of a superuser."))
        if is_ranking_role(membership.role) and not getattr(actor, "is_superuser", False):
            raise PermissionDenied(_("Only a superuser may end a ranking governance membership."))
        if membership.end_date is not None:
            return membership

        effective_end = end_date or timezone.localdate()
        if membership.start_date and effective_end < membership.start_date:
            effective_end = membership.start_date

        with transaction.atomic():
            was_primary = membership.is_primary
            membership.end_date = effective_end
            membership.is_primary = False
            membership.save(update_fields=["end_date", "is_primary"])
            if was_primary:
                remaining = Membership.objects.filter(
                    member_id=membership.member_id, end_date__isnull=True
                ).order_by("start_date", "pk")
                replacement = remaining.exclude(org_unit__type=OrgUnitType.GOVERNING_BODY).first() or remaining.first()
                if replacement is not None:
                    replacement.is_primary = True
                    replacement.save(update_fields=["is_primary"])

        return membership
