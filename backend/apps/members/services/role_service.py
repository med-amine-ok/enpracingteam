from __future__ import annotations

from django.contrib.auth.models import Group
from django.db import IntegrityError, transaction
from django.utils.text import slugify
from django.utils.translation import gettext as _
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.members.models import MemberRoleType, Role, RoleCapability, RoleScopeLevel
from apps.members.services.group_sync_service import (
    PREDEFINED_PERMISSION_GROUPS,
    RANKING_GROUPS,
    ROLE_TYPE_TO_GROUP,
    STAFF_GROUPS,
)

# Metadata for the 7 fixed predefined permission groups (4 operational + 3 ranking).
PERMISSION_GROUP_METADATA: dict[str, dict[str, str | bool]] = {
    "Admins": {
        "category": "operational",
        "description": "Full administrative permissions (Global for Board/Superuser, or Technical Team Subtree for team admins).",
        "scope_summary": "Global or Technical Team Subtree",
        "grants_django_admin_staff": True,
    },
    "Department Heads": {
        "category": "operational",
        "description": "Department head authority strictly scoped to the member's own department (Work Orders, Deliverables, Reviews, Subsystems).",
        "scope_summary": "Own Department",
        "grants_django_admin_staff": False,
    },
    "Project Managers": {
        "category": "operational",
        "description": "Project management authority strictly scoped to the assigned project (project metadata, ProjectMember roster, coordination).",
        "scope_summary": "Own Project",
        "grants_django_admin_staff": False,
    },
    "Members": {
        "category": "operational",
        "description": "Standard operational member permissions (assigned Deliverables, Milestones, assigned Subsystem non-validation steps, Proposals).",
        "scope_summary": "Assigned Deliverables & Subsystems",
        "grants_django_admin_staff": False,
    },
    "Ranking Admins": {
        "category": "ranking",
        "description": "Confidential ranking administrator access (view score snapshots, quality inputs, calculation runs, and ranking audit logs).",
        "scope_summary": "Isolated Ranking Schema",
        "grants_django_admin_staff": False,
    },
    "Ranking Config Admins": {
        "category": "ranking",
        "description": "Confidential ranking formula configuration access (create/update FormulaVersion).",
        "scope_summary": "Isolated Ranking Schema",
        "grants_django_admin_staff": False,
    },
    "Ranking Publish Admins": {
        "category": "ranking",
        "description": "Confidential ranking publication access (trigger and publish CalculationRun).",
        "scope_summary": "Isolated Ranking Schema",
        "grants_django_admin_staff": False,
    },
}


class RoleService:
    """
    Domain service managing ERP Role definitions (org catalog & project-specific roles)
    and binding strictly to the 7 predefined Django auth.Groups.
    """

    @classmethod
    def list_permission_groups(cls) -> list[dict]:
        """Return the read-only catalog of the 7 predefined auth.Groups (4 operational + 3 ranking)."""
        existing = {
            g.name: g
            for g in Group.objects.filter(name__in=PREDEFINED_PERMISSION_GROUPS).prefetch_related(
                "permissions"
            )
        }
        result: list[dict] = []
        for gname in PREDEFINED_PERMISSION_GROUPS:
            grp = existing.get(gname)
            if grp is None:
                grp, _created = Group.objects.get_or_create(name=gname)
                perm_count = grp.permissions.count()
            else:
                perm_count = len(grp.permissions.all())
            meta = PERMISSION_GROUP_METADATA[gname]
            result.append(
                {
                    "id": grp.id,
                    "name": grp.name,
                    "category": meta["category"],
                    "description": meta["description"],
                    "scope_summary": meta["scope_summary"],
                    "grants_django_admin_staff": gname in STAFF_GROUPS,
                    "permissions_count": perm_count,
                }
            )
        return result

    @staticmethod
    def _validate_predefined_group(permission_group: Group | None, role_type: str) -> Group:
        if permission_group is None:
            default_name = ROLE_TYPE_TO_GROUP.get(role_type, "Members")
            grp, _created = Group.objects.get_or_create(name=default_name)
            return grp

        if permission_group.name not in PREDEFINED_PERMISSION_GROUPS:
            raise ValidationError(
                {
                    "permission_group_id": _(
                        "Group '%(name)s' is not one of the 7 predefined permission groups."
                    )
                    % {"name": permission_group.name}
                }
            )
        return permission_group

    @staticmethod
    def _generate_unique_code(
        name: str,
        explicit_code: str | None = None,
        *,
        project_id: int | None = None,
        exclude_pk: int | None = None,
    ) -> str:
        if explicit_code is not None:
            raw = explicit_code.strip()
            if not raw:
                raise ValidationError({"code": _("Code cannot be blank when provided.")})
            slug = slugify(raw)
            if not slug:
                raise ValidationError({"code": _("Code must contain alphanumeric characters.")})
            qs = Role.objects.filter(code=slug)
            if exclude_pk is not None:
                qs = qs.exclude(pk=exclude_pk)
            if qs.exists():
                raise ValidationError({"code": _("A role with code '%(code)s' already exists.") % {"code": slug}})
            return slug

        prefix = f"p{project_id}-" if project_id is not None else ""
        base = f"{prefix}{slugify(name)}"[:90] or f"{prefix}role"
        candidate = base
        idx = 2
        while Role.objects.filter(code=candidate).exclude(pk=exclude_pk).exists():
            candidate = f"{base[:85]}-{idx}"
            idx += 1
        return candidate

    @staticmethod
    def _check_duplicate_name(
        name: str, scope: str, project_id: int | None, *, exclude_pk: int | None = None
    ) -> None:
        if project_id is None:
            qs = Role.objects.filter(project__isnull=True, scope=scope, name__iexact=name)
        else:
            qs = Role.objects.filter(project_id=project_id, name__iexact=name)
        if exclude_pk is not None:
            qs = qs.exclude(pk=exclude_pk)
        if qs.exists():
            raise ValidationError({"name": _("A role with this name already exists in this scope or project.")})

    @staticmethod
    def _project_membership_count(role: Role) -> int:
        # Forward-compatible with Phase 2 (ProjectMember.role_ref).
        rel = getattr(role, "project_memberships", None)
        return rel.count() if rel is not None else 0

    @staticmethod
    def _validate_scope_bindings(
        org_unit,
        subsystem,
        project,
        *,
        role_type: str | None = None,
    ):
        if subsystem is not None:
            if role_type is not None and role_type != MemberRoleType.MEMBER:
                raise ValidationError(
                    {
                        "subsystem_id": _(
                            "Only roles with role_type='member' can be scoped to a subsystem; "
                            "heads of department and admins cover the whole department."
                        )
                    }
                )
            if org_unit is None:
                org_unit = subsystem.org_unit
            elif org_unit.pk != subsystem.org_unit_id:
                raise ValidationError(
                    {"subsystem_id": _("Role subsystem must belong to the selected org_unit.")}
                )
            if project is not None and subsystem.project_id != project.pk:
                raise ValidationError(
                    {"subsystem_id": _("Project-specific role subsystem must belong to the same project.")}
                )
        if org_unit is not None and not org_unit.is_active:
            raise ValidationError({"org_unit_id": _("Selected org_unit must be active.")})
        return org_unit, subsystem

    @classmethod
    def create(cls, actor, data: dict) -> Role:
        payload = dict(data)
        name = (payload.get("name") or "").strip()
        if not name:
            raise ValidationError({"name": _("Name cannot be blank.")})
        payload["name"] = name

        role_type = payload.get("role_type")
        scope = payload.get("scope")
        project = payload.get("project")
        org_unit, subsystem = cls._validate_scope_bindings(
            payload.get("org_unit"), payload.get("subsystem"), project, role_type=role_type
        )
        if org_unit is not None:
            payload["org_unit"] = org_unit
        if subsystem is not None:
            payload["subsystem"] = subsystem
        default_scope_level = payload.get("default_scope_level") or (
            RoleScopeLevel.SUBSYSTEM if subsystem is not None else RoleScopeLevel.DEPARTMENT
        )
        payload["default_scope_level"] = default_scope_level

        permission_group = cls._validate_predefined_group(
            payload.get("permission_group"), role_type
        )
        payload["permission_group"] = permission_group

        if permission_group.name in RANKING_GROUPS:
            if not getattr(actor, "is_superuser", False):
                raise PermissionDenied(_("Only a superuser may create confidential ranking governance roles."))
            if payload.get("grants_executive_bureau"):
                raise ValidationError(
                    {"grants_executive_bureau": _("Ranking roles cannot grant Executive Bureau membership.")}
                )
            if payload.get("is_leadership"):
                raise ValidationError(
                    {"is_leadership": _("Ranking roles must have is_leadership=False.")}
                )
            if role_type != MemberRoleType.MEMBER:
                raise ValidationError(
                    {"role_type": _("Ranking roles must use role_type='member' to preserve operational isolation.")}
                )

        # SEC-M11: ADMIN and HEAD_OF_DEPARTMENT roles must always have is_leadership=True
        # so Department Head non-leadership guards cannot be bypassed via custom roles.
        if role_type in (MemberRoleType.ADMIN, MemberRoleType.HEAD_OF_DEPARTMENT):
            payload["is_leadership"] = True

        # Validate dynamic capabilities list against RoleCapability choices
        caps = payload.get("capabilities")
        if caps is not None:
            valid_caps = set(RoleCapability.values)
            bad = [c for c in caps if c not in valid_caps]
            if bad:
                raise ValidationError({"capabilities": _("Unknown capabilities: %(caps)s") % {"caps": ", ".join(bad)}})
            if RoleCapability.SYSTEM_ADMIN in caps and not getattr(actor, "is_superuser", False):
                raise PermissionDenied(_("Only a superuser may grant the system.admin capability."))
            payload["capabilities"] = sorted(set(caps))

        # New custom roles default grants_executive_bureau=False (never auto-enrolls project leads).
        payload["grants_executive_bureau"] = bool(payload.get("grants_executive_bureau", False))
        payload["is_system_seeded"] = False

        if "can_be_project_manager" not in payload and permission_group.name == "Project Managers":
            payload["can_be_project_manager"] = True

        cls._check_duplicate_name(name, scope, project.pk if project else None)

        explicit_code = payload.pop("code", None)
        payload["code"] = cls._generate_unique_code(
            name, explicit_code, project_id=project.pk if project else None
        )

        try:
            with transaction.atomic():
                return Role.objects.create(**payload)
        except IntegrityError as exc:
            raise ValidationError({"name": _("Duplicate role name or code.")}) from exc

    @classmethod
    def update(cls, actor, role: Role, data: dict) -> Role:
        payload = dict(data)
        payload.pop("is_system_seeded", None)

        if "name" in payload:
            name = (payload["name"] or "").strip()
            if not name:
                raise ValidationError({"name": _("Name cannot be blank.")})
            payload["name"] = name
        else:
            name = role.name

        new_scope = payload.get("scope", role.scope)
        new_role_type = payload.get("role_type", role.role_type)
        new_project = payload.get("project", role.project)
        new_org_unit = payload.get("org_unit", role.org_unit)
        new_subsystem = payload.get("subsystem", role.subsystem)
        if "org_unit" in payload or "subsystem" in payload or "project" in payload or "role_type" in payload:
            new_org_unit, new_subsystem = cls._validate_scope_bindings(
                new_org_unit, new_subsystem, new_project, role_type=new_role_type
            )
            payload["org_unit"] = new_org_unit
            payload["subsystem"] = new_subsystem

        if "project" in payload and (new_project.pk if new_project else None) != role.project_id:
            if role.memberships.exists() or cls._project_membership_count(role) > 0:
                raise ValidationError(
                    {"project_id": _("Cannot reassign project on a role that is already assigned to members.")}
                )

        if "permission_group" in payload:
            new_group = cls._validate_predefined_group(payload["permission_group"], new_role_type)
            payload["permission_group"] = new_group
        else:
            new_group = role.permission_group

        if new_group is not None and new_group.name in RANKING_GROUPS:
            if not getattr(actor, "is_superuser", False):
                raise PermissionDenied(_("Only a superuser may modify confidential ranking governance roles."))
            if payload.get("grants_executive_bureau", role.grants_executive_bureau):
                raise ValidationError(
                    {"grants_executive_bureau": _("Ranking roles cannot grant Executive Bureau membership.")}
                )
            if payload.get("is_leadership", role.is_leadership):
                raise ValidationError(
                    {"is_leadership": _("Ranking roles must have is_leadership=False.")}
                )
            if new_role_type != MemberRoleType.MEMBER:
                raise ValidationError(
                    {"role_type": _("Ranking roles must use role_type='member'.")}
                )

        if new_role_type in (MemberRoleType.ADMIN, MemberRoleType.HEAD_OF_DEPARTMENT):
            payload["is_leadership"] = True

        if "capabilities" in payload and payload["capabilities"] is not None:
            caps = payload["capabilities"]
            valid_caps = set(RoleCapability.values)
            bad = [c for c in caps if c not in valid_caps]
            if bad:
                raise ValidationError({"capabilities": _("Unknown capabilities: %(caps)s") % {"caps": ", ".join(bad)}})
            if (
                RoleCapability.SYSTEM_ADMIN in caps
                and RoleCapability.SYSTEM_ADMIN not in (role.capabilities or [])
                and not getattr(actor, "is_superuser", False)
            ):
                raise PermissionDenied(_("Only a superuser may grant the system.admin capability."))
            payload["capabilities"] = sorted(set(caps))

        cls._check_duplicate_name(
            name, new_scope, new_project.pk if new_project else None, exclude_pk=role.pk
        )

        if "code" in payload:
            if role.is_system_seeded and payload["code"] != role.code:
                raise ValidationError({"code": _("Cannot change the code of a system-seeded role.")})
            payload["code"] = cls._generate_unique_code(
                name,
                payload["code"],
                project_id=new_project.pk if new_project else None,
                exclude_pk=role.pk,
            )

        try:
            with transaction.atomic():
                for field, value in payload.items():
                    setattr(role, field, value)
                role.save()
        except IntegrityError as exc:
            raise ValidationError({"name": _("Duplicate role name or code.")}) from exc

        return role

    @classmethod
    def delete(cls, actor, role: Role) -> None:
        if role.is_system_seeded:
            raise ValidationError({"detail": _("Cannot delete a system-seeded role.")})

        blocking: dict[str, int] = {}
        m_count = role.memberships.count()
        if m_count:
            blocking["memberships"] = m_count
        pm_count = cls._project_membership_count(role)
        if pm_count:
            blocking["project_memberships"] = pm_count

        if blocking:
            raise ValidationError(
                {
                    "detail": _("Cannot delete role because it is still referenced by member assignments."),
                    "blocking_relations": blocking,
                }
            )

        with transaction.atomic():
            role.delete()
