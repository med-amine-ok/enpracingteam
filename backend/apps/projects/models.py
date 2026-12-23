import uuid

from django.core.validators import MaxValueValidator
from django.db import models
from django.db.models import F, Q
from django.utils.translation import gettext_lazy as _


class ProjectType(models.TextChoices):
    CLUB = "club", _("Club")
    TECHNICAL = "technical", _("Technical")


class ProjectHierarchyRole(models.TextChoices):
    PROGRAM = "program", _("Program")
    PART = "part", _("Part")


class ProjectStatus(models.TextChoices):
    PLANNED = "planned", _("Planned")
    ACTIVE = "active", _("Active")
    COMPLETED = "completed", _("Completed")
    ON_HOLD = "on_hold", _("On hold")


class Project(models.Model):
    # Stable identifier used by the seed command. NULL for projects created by hand.
    code = models.SlugField(_("code"), max_length=100, unique=True, null=True, blank=True)
    name = models.CharField(_("name"), max_length=255)
    # The prefix of its tasks' references (EV27 → EV27-001), chosen by who manages it. Empty: "P" and its id.
    key = models.CharField(_("reference key"), max_length=10, blank=True, default="")
    project_type = models.CharField(
        _("project type"),
        max_length=20,
        choices=ProjectType.choices,
        default=ProjectType.CLUB,
    )
    hierarchy_role = models.CharField(
        _("hierarchy role"),
        max_length=20,
        choices=ProjectHierarchyRole.choices,
        null=True,
        blank=True,
        default=None,
    )
    parent_project = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="sub_projects",
        verbose_name=_("parent program"),
    )
    # Optional association for Club projects linked to a Technical Program or Part.
    related_technical_project = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="related_club_projects",
        verbose_name=_("related technical project"),
    )
    # Owning OrgUnit (club department, or technical team like fs-team / rov-team).
    org_unit = models.ForeignKey(
        "members.OrgUnit", on_delete=models.PROTECT, related_name="projects",
        verbose_name=_("organisational unit"),
    )
    # Legacy M2M kept in sync with task_management.ProjectDepartment during transition.
    departments = models.ManyToManyField(
        "members.OrgUnit", blank=True, related_name="participating_projects", verbose_name=_("departments involved"),
    )
    description = models.TextField(_("description"), blank=True)
    start_date = models.DateField(_("start date"), null=True, blank=True)
    end_date = models.DateField(_("end date"), null=True, blank=True)
    status = models.CharField(_("status"), max_length=20, choices=ProjectStatus.choices)
    progress = models.PositiveSmallIntegerField(
        _("progress"), default=0, validators=[MaxValueValidator(100)]
    )
    project_manager = models.ForeignKey(
        "members.Member", null=True, blank=True,
        on_delete=models.PROTECT, related_name="managed_projects", verbose_name=_("project manager"),
    )
    # The season the project belongs to: its progress is the equal-weighted average of its Projects
    # (documentation/documentation_Tasks, specification §6.4).
    season = models.ForeignKey(
        "task_management.Season", null=True, blank=True, on_delete=models.SET_NULL, related_name="projects",
        verbose_name=_("season"),
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("project")
        verbose_name_plural = _("projects")
        indexes = [
            models.Index(fields=["project_type"], name="idx_project_type"),
            models.Index(fields=["hierarchy_role"], name="idx_project_hierarchy_role"),
            models.Index(fields=["parent_project"], name="idx_project_parent"),
            models.Index(fields=["related_technical_project"], name="idx_project_related_tech"),
            models.Index(fields=["status"], name="idx_project_status"),
            models.Index(fields=["season"], name="idx_project_season"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__isnull=True) | Q(start_date__isnull=True) | Q(end_date__gte=F("start_date")),
                name="ck_project_dates",
            ),
            models.CheckConstraint(
                condition=~Q(parent_project=F("id")),
                name="ck_project_not_own_parent",
            ),
            models.CheckConstraint(
                condition=~Q(related_technical_project=F("id")),
                name="ck_project_related_tech_not_self",
            ),
            models.CheckConstraint(
                condition=Q(related_technical_project__isnull=True) | Q(project_type=ProjectType.CLUB),
                name="ck_project_related_tech_club_only",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        project_type=ProjectType.CLUB,
                        hierarchy_role__isnull=True,
                        parent_project__isnull=True,
                    )
                    | Q(
                        project_type=ProjectType.TECHNICAL,
                        hierarchy_role__isnull=False,
                        hierarchy_role=ProjectHierarchyRole.PROGRAM,
                        parent_project__isnull=True,
                    )
                    | Q(
                        project_type=ProjectType.TECHNICAL,
                        hierarchy_role__isnull=False,
                        hierarchy_role=ProjectHierarchyRole.PART,
                        parent_project__isnull=False,
                    )
                ),
                name="ck_project_type_hierarchy_consistency",
            ),
            models.UniqueConstraint(fields=["key"], condition=~Q(key=""), name="uniq_project_key"),
        ]

    @staticmethod
    def infer_project_type(org_unit) -> str:
        """Club for projects created under club departments/poles; Technical for all other org units."""
        from apps.members.models import CLUB_UNIT_TYPES

        if org_unit is not None and getattr(org_unit, "type", None) in CLUB_UNIT_TYPES:
            return ProjectType.CLUB
        return ProjectType.TECHNICAL

    @staticmethod
    def infer_hierarchy_role(
        project_type: str | None = None,
        parent_project=None,
    ) -> str | None:
        """Conditional hierarchy role: NULL for Club projects; Part or Program for Technical projects."""
        if project_type == ProjectType.CLUB:
            return None
        if parent_project is not None:
            return ProjectHierarchyRole.PART
        return ProjectHierarchyRole.PROGRAM

    @property
    def is_club(self) -> bool:
        return self.project_type == ProjectType.CLUB

    @property
    def is_technical(self) -> bool:
        return self.project_type == ProjectType.TECHNICAL

    @property
    def is_program(self) -> bool:
        return self.hierarchy_role == ProjectHierarchyRole.PROGRAM

    @property
    def is_part(self) -> bool:
        return self.hierarchy_role == ProjectHierarchyRole.PART

    def save(self, *args, **kwargs):
        if self._state.adding:
            # Automatically align project_type with owning org_unit when created with default/omitted type.
            if self.org_unit_id is not None and (
                not self.project_type or self.project_type == ProjectType.CLUB
            ):
                inferred_type = self.infer_project_type(self.org_unit)
                if not self.project_type or inferred_type != ProjectType.CLUB:
                    self.project_type = inferred_type
            # Keep hierarchy_role consistent on creation when omitted.
            if self.project_type == ProjectType.CLUB:
                if self.hierarchy_role == "":
                    self.hierarchy_role = None
            elif self.project_type == ProjectType.TECHNICAL:
                if not self.hierarchy_role:
                    self.hierarchy_role = (
                        ProjectHierarchyRole.PART
                        if self.parent_project_id is not None
                        else ProjectHierarchyRole.PROGRAM
                    )
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class ProjectMemberScope(models.TextChoices):
    PROJECT = "project", _("Project")
    DEPARTMENT = "department", _("Department")
    SUBSYSTEM = "subsystem", _("Subsystem")


class ProjectMember(models.Model):
    project = models.ForeignKey(
        Project, on_delete=models.CASCADE, related_name="members", verbose_name=_("project")
    )
    member = models.ForeignKey(
        "members.Member", on_delete=models.PROTECT, related_name="project_memberships", verbose_name=_("member")
    )
    # Typed role reference (nullable for backward compatibility with legacy rows).
    role_ref = models.ForeignKey(
        "members.Role",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="project_memberships",
        verbose_name=_("role reference"),
    )
    # Kept in sync with role_ref.name for backward compatibility.
    role = models.CharField(_("role in the project"), max_length=150, blank=True)
    scope_type = models.CharField(
        _("scope type"),
        max_length=20,
        choices=ProjectMemberScope.choices,
        default=ProjectMemberScope.PROJECT,
    )
    org_unit = models.ForeignKey(
        "members.OrgUnit",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="project_member_assignments",
        verbose_name=_("scoped organisational unit"),
    )
    subsystem = models.ForeignKey(
        "subsystems.Subsystem",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="project_member_assignments",
        verbose_name=_("scoped subsystem"),
    )
    is_project_manager = models.BooleanField(_("project manager"), default=False)
    assigned_by = models.ForeignKey(
        "members.Member",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_project_members",
        verbose_name=_("assigned by"),
    )
    start_date = models.DateField(_("start date"), null=True, blank=True)
    end_date = models.DateField(_("end date"), null=True, blank=True)
    is_active = models.BooleanField(_("active"), default=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("project member")
        verbose_name_plural = _("project members")
        indexes = [
            models.Index(fields=["project", "is_active"], name="idx_pm_project_active"),
            models.Index(fields=["member", "is_active"], name="idx_pm_member_active"),
            models.Index(fields=["subsystem"], name="idx_pm_subsystem"),
        ]
        constraints = [
            # At most one active designated Project Manager per project at DB level.
            models.UniqueConstraint(
                fields=["project"],
                condition=Q(is_project_manager=True, is_active=True),
                name="uq_project_one_active_pm",
            ),
            # Prevent duplicate active typed-role assignments (department-scoped without subsystem).
            models.UniqueConstraint(
                fields=["project", "member", "role_ref", "org_unit"],
                condition=Q(
                    is_active=True,
                    role_ref__isnull=False,
                    org_unit__isnull=False,
                    subsystem__isnull=True,
                ),
                name="uq_pm_active_proj_mem_role_unit_nosub",
            ),
            # Prevent duplicate active typed-role assignments on a specific subsystem (allows multi-subsystem!).
            models.UniqueConstraint(
                fields=["project", "member", "role_ref", "org_unit", "subsystem"],
                condition=Q(
                    is_active=True,
                    role_ref__isnull=False,
                    org_unit__isnull=False,
                    subsystem__isnull=False,
                ),
                name="uq_pm_active_proj_mem_role_unit_sub",
            ),
            models.UniqueConstraint(
                fields=["project", "member", "role_ref"],
                condition=Q(is_active=True, role_ref__isnull=False, org_unit__isnull=True),
                name="uq_pm_active_proj_mem_role_nounit",
            ),
            # Prevent duplicate active legacy rows where role_ref is NULL.
            models.UniqueConstraint(
                fields=["project", "member", "role"],
                condition=Q(is_active=True, role_ref__isnull=True),
                name="uq_pm_active_proj_mem_legacy_norole",
            ),
            models.CheckConstraint(
                condition=Q(subsystem__isnull=True) | Q(org_unit__isnull=False),
                name="ck_pm_subsystem_requires_org_unit",
            ),
            models.CheckConstraint(
                condition=Q(end_date__isnull=True) | Q(start_date__isnull=True) | Q(end_date__gte=F("start_date")),
                name="ck_project_member_dates",
            ),
        ]

    def save(self, *args, **kwargs):
        if self.role_ref_id is not None and not self.role:
            self.role = self.role_ref.name
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.member} on {self.project}"


class WizardWorkflowType(models.TextChoices):
    CLUB = "club", _("Club project")
    TECHNICAL = "technical", _("Technical project")


class WizardDraftStatus(models.TextChoices):
    IN_PROGRESS = "in_progress", _("In progress")
    COMMITTED = "committed", _("Committed")
    DISCARDED = "discarded", _("Discarded")


class ProjectWizardDraft(models.Model):
    """
    Resumable JSONB staging draft for the dual-path Project Creation Wizard
    (Workflow A: Club Project, Workflow B: Technical Project).

    Uses optimistic locking (`version`) on per-step saves and commits atomically
    in a single DB transaction (`ProjectWizardService.commit`).
    """

    id = models.UUIDField(_("ID"), primary_key=True, default=uuid.uuid4, editable=False)
    created_by = models.ForeignKey(
        "members.Member",
        on_delete=models.PROTECT,
        related_name="wizard_drafts",
        verbose_name=_("created by"),
    )
    workflow_type = models.CharField(
        _("workflow type"),
        max_length=20,
        choices=WizardWorkflowType.choices,
        default=WizardWorkflowType.CLUB,
    )
    status = models.CharField(
        _("status"),
        max_length=20,
        choices=WizardDraftStatus.choices,
        default=WizardDraftStatus.IN_PROGRESS,
    )
    current_step = models.CharField(_("current step"), max_length=40, default="basics")
    version = models.PositiveIntegerField(_("version"), default=1)
    payload = models.JSONField(_("payload"), default=dict, blank=True)
    committed_project = models.ForeignKey(
        Project,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="source_wizard_drafts",
        verbose_name=_("committed project"),
    )
    idempotency_key = models.CharField(
        _("idempotency key"), max_length=128, null=True, blank=True, db_index=True
    )
    commit_summary = models.JSONField(_("commit summary"), default=dict, blank=True)
    committed_at = models.DateTimeField(_("committed at"), null=True, blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("project wizard draft")
        verbose_name_plural = _("project wizard drafts")
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["created_by", "status"], name="idx_wizdraft_owner_status"),
            models.Index(fields=["status", "updated_at"], name="idx_wizdraft_status_updated"),
        ]

    def __str__(self):
        return f"WizardDraft({self.id}, {self.workflow_type}, {self.status}, v{self.version})"
