import uuid

from django.core.validators import MaxValueValidator
from django.db import models
from django.db.models import F, Q
from django.utils.translation import gettext_lazy as _


class ProjectCategory(models.TextChoices):
    FORMULA_STUDENT = "formula_student", _("Formula Student")
    IC = "ic", _("Internal combustion (IC)")
    EV = "ev", _("Electric (EV)")
    COMPLEMENTARY = "complementary_competition", _("Complementary competition")
    CLUB = "club_project", _("Club project")


class ProjectKind(models.TextChoices):
    CLUB = "club", _("Club project")
    TECHNICAL_PROGRAM = "technical_program", _("Main technical program")
    TECHNICAL_PART = "technical_part", _("Technical program part")
    TECHNICAL_STANDALONE = "technical_standalone", _("Complementary technical project")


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
    category = models.CharField(_("category"), max_length=30, choices=ProjectCategory.choices)
    project_kind = models.CharField(
        _("project kind"),
        max_length=30,
        choices=ProjectKind.choices,
        default=ProjectKind.CLUB,
    )
    parent_project = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="sub_projects",
        verbose_name=_("parent project"),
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
            models.Index(fields=["category"], name="idx_project_category"),
            models.Index(fields=["project_kind"], name="idx_project_kind"),
            models.Index(fields=["parent_project"], name="idx_project_parent"),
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
            models.UniqueConstraint(fields=["key"], condition=~Q(key=""), name="uniq_project_key"),
        ]

    @staticmethod
    def infer_project_kind(category: str, parent_project=None) -> str:
        """Derive the canonical ProjectKind for a given ProjectCategory."""
        if category == ProjectCategory.CLUB:
            return ProjectKind.CLUB
        if category == ProjectCategory.FORMULA_STUDENT:
            return ProjectKind.TECHNICAL_PROGRAM
        if category in (ProjectCategory.IC, ProjectCategory.EV):
            return ProjectKind.TECHNICAL_PART
        if category == ProjectCategory.COMPLEMENTARY:
            return (
                ProjectKind.TECHNICAL_PART
                if parent_project is not None
                else ProjectKind.TECHNICAL_STANDALONE
            )
        return ProjectKind.CLUB

    @property
    def is_technical(self) -> bool:
        return self.project_kind != ProjectKind.CLUB and self.category != ProjectCategory.CLUB

    def save(self, *args, **kwargs):
        if (
            self._state.adding
            and self.project_kind == ProjectKind.CLUB
            and self.category
            and self.category != ProjectCategory.CLUB
        ):
            self.project_kind = self.infer_project_kind(
                self.category, parent_project=self.parent_project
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
        ]
        constraints = [
            # At most one active designated Project Manager per project at DB level.
            models.UniqueConstraint(
                fields=["project"],
                condition=Q(is_project_manager=True, is_active=True),
                name="uq_project_one_active_pm",
            ),
            # Prevent duplicate active typed-role assignments (with or without scoped org_unit).
            models.UniqueConstraint(
                fields=["project", "member", "role_ref", "org_unit"],
                condition=Q(is_active=True, role_ref__isnull=False, org_unit__isnull=False),
                name="uq_pm_active_proj_mem_role_unit",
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
