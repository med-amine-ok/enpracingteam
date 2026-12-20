from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy


class SubsystemStatus(models.TextChoices):
    PLANNED = "planned", _("Planned")
    ACTIVE = "active", _("Active")
    # Context: "Blocked" is masculine here (un sous-système bloqué), feminine for a task.
    BLOCKED = "blocked", pgettext_lazy("subsystem status", "Blocked")
    COMPLETE = "complete", _("Complete")


class SubsystemStatusSource(models.TextChoices):
    MANUAL = "manual", _("Manual")
    WORK_ORDER = "work_order", _("Work order activation")
    LIFECYCLE_STEP = "lifecycle_step", _("Lifecycle step progression")
    SEED = "seed", _("System seed")
    MIGRATION = "migration", _("Migration backfill")


class MemberLevel(models.TextChoices):
    """Duplicated from apps.members on purpose: same meaning (main/junior),
    kept separate to avoid a cross-app import."""

    MAIN = "main", _("Main")
    JUNIOR = "junior", _("Junior")


class Subsystem(models.Model):
    # Stable identifier used by the seed command. NULL for subsystems created by hand.
    code = models.SlugField(_("code"), max_length=100, unique=True, null=True, blank=True)
    name = models.CharField(_("name"), max_length=255)
    description = models.TextField(_("description"), blank=True, default="")
    project = models.ForeignKey(
        "projects.Project", on_delete=models.PROTECT, related_name="subsystems", verbose_name=_("project")
    )
    # Technical org unit (fs_department or technical_department) that owns it. Enforced in services.
    org_unit = models.ForeignKey(
        "members.OrgUnit",
        on_delete=models.PROTECT,
        related_name="subsystems",
        verbose_name=_("technical department"),
    )
    parent_subsystem = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="children",
        verbose_name=_("parent subsystem"),
    )
    status = models.CharField(
        _("status"), max_length=20, choices=SubsystemStatus.choices, default=SubsystemStatus.PLANNED
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("subsystem")
        verbose_name_plural = _("subsystems")
        indexes = [
            models.Index(fields=["status"], name="idx_subsystem_status"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~Q(parent_subsystem=F("id")), name="ck_subsystem_not_own_parent"
            ),
        ]

    def __str__(self):
        return self.name


class SubsystemStatusHistory(models.Model):
    """Immutable audit log of every Subsystem.status change (manual or automatic)."""

    subsystem = models.ForeignKey(
        Subsystem,
        on_delete=models.CASCADE,
        related_name="status_history",
        verbose_name=_("subsystem"),
    )
    from_status = models.CharField(
        _("previous status"),
        max_length=20,
        choices=SubsystemStatus.choices,
        blank=True,
        default="",
    )
    to_status = models.CharField(
        _("new status"),
        max_length=20,
        choices=SubsystemStatus.choices,
    )
    source = models.CharField(
        _("source"),
        max_length=30,
        choices=SubsystemStatusSource.choices,
        default=SubsystemStatusSource.MANUAL,
    )
    changed_by = models.ForeignKey(
        "members.Member",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="subsystem_status_changes",
        verbose_name=_("changed by"),
    )
    reason = models.TextField(_("reason"), blank=True, default="")
    changed_at = models.DateTimeField(_("changed at"), default=timezone.now, db_index=True)

    class Meta:
        verbose_name = _("subsystem status history")
        verbose_name_plural = _("subsystem status histories")
        ordering = ["-changed_at", "-id"]
        indexes = [
            models.Index(fields=["subsystem", "-changed_at"], name="idx_sub_status_hist_sub_at"),
        ]

    def __str__(self):
        return f"{self.subsystem}: {self.from_status or '(init)'} -> {self.to_status}"


# The standard Formula Student lifecycle, from documentation/ENP_Racing_ERP_Schema_Guide.md (section 5.3),
# created by seed_lifecycle_steps: the name saved in the database (French, as in the guide), the same name
# to show in the reader's language, and whether a leader of the subsystem's unit validates the step
# (guide, section 15). Edit the list, then re-run the command.
STANDARD_STEPS = [
    ("Étude & recherche", pgettext_lazy("lifecycle step", "Study & research"), False),
    ("Conception CAD", pgettext_lazy("lifecycle step", "CAD design"), False),
    ("Simulation", pgettext_lazy("lifecycle step", "Simulation"), False),
    ("Validation par le chef", pgettext_lazy("lifecycle step", "Validation by the head"), True),
    ("Fabrication / achat", pgettext_lazy("lifecycle step", "Manufacturing / purchasing"), False),
    ("Contrôle réception", pgettext_lazy("lifecycle step", "Incoming inspection"), False),
    ("Intégration atelier", pgettext_lazy("lifecycle step", "Workshop integration"), False),
]
_STANDARD_NAMES = {saved: translated for saved, translated, _validation in STANDARD_STEPS}


def step_display_name(name):
    """A step name as saved, in the current language if it is a standard step's; a step added or
    renamed by the team is data, shown as typed."""
    translated = _STANDARD_NAMES.get(name)
    return str(translated) if translated is not None else name


class LifecycleStep(models.Model):
    step_order = models.IntegerField(_("order"))
    name = models.CharField(_("name"), max_length=150)
    # NULL = global reusable template step; non-null = project-scoped custom lifecycle step.
    project = models.ForeignKey(
        "projects.Project",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="custom_lifecycle_steps",
        verbose_name=_("project"),
    )
    applies_to_ic = models.BooleanField(_("applies to IC"), default=True)
    applies_to_ev = models.BooleanField(_("applies to EV"), default=True)
    # Ticked only by a leader of the subsystem's unit ("Validation par le chef"); kept in sync with
    # `is_validation_step` so legacy and consolidated callers always agree.
    requires_validation = models.BooleanField(_("validated by a unit leader"), default=False)
    is_validation_step = models.BooleanField(_("validation step"), default=False)
    is_system_seeded = models.BooleanField(_("system seeded"), default=False)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    class Meta:
        verbose_name = _("lifecycle step")
        verbose_name_plural = _("lifecycle steps")
        ordering = ["step_order", "id"]
        indexes = [
            models.Index(fields=["project"], name="idx_lifecyclestep_project"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["step_order"],
                condition=Q(project__isnull=True),
                name="uq_lifecyclestep_template_order",
            ),
            models.UniqueConstraint(
                Lower("name"),
                "project",
                condition=Q(project__isnull=False),
                name="uq_lifecyclestep_proj_lower_name",
            ),
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._orig_requires_validation = self.requires_validation
        self._orig_is_validation_step = self.is_validation_step

    def save(self, *args, **kwargs):
        # Keep requires_validation and is_validation_step synchronized seamlessly.
        if self.pk is None:
            val = bool(self.requires_validation or self.is_validation_step)
            self.requires_validation = val
            self.is_validation_step = val
        else:
            req_changed = self.requires_validation != self._orig_requires_validation
            val_changed = self.is_validation_step != self._orig_is_validation_step
            if val_changed and not req_changed:
                self.requires_validation = bool(self.is_validation_step)
            elif req_changed and not val_changed:
                self.is_validation_step = bool(self.requires_validation)
            elif self.requires_validation != self.is_validation_step:
                self.requires_validation = bool(self.is_validation_step)

        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            uf = set(update_fields)
            if "requires_validation" in uf or "is_validation_step" in uf:
                uf.update({"requires_validation", "is_validation_step"})
                kwargs["update_fields"] = list(uf)

        super().save(*args, **kwargs)
        self._orig_requires_validation = self.requires_validation
        self._orig_is_validation_step = self.is_validation_step

    def __str__(self):
        return f"{self.step_order}. {self.display_name}"

    @property
    def display_name(self):
        """The name to show, in the reader's language for a standard step (see step_display_name)."""
        return step_display_name(self.name)

    @property
    def is_custom(self) -> bool:
        return self.project_id is not None


class SubsystemStepProgress(models.Model):
    subsystem = models.ForeignKey(
        Subsystem, on_delete=models.CASCADE, related_name="step_progress", verbose_name=_("subsystem")
    )
    lifecycle_step = models.ForeignKey(
        LifecycleStep, on_delete=models.PROTECT, related_name="progress_rows", verbose_name=_("lifecycle step")
    )
    step_order = models.PositiveIntegerField(_("order"), default=0)
    is_validation_step_override = models.BooleanField(
        _("validation step override"),
        null=True,
        blank=True,
        default=None,
    )
    is_complete = models.BooleanField(_("step completed"), default=False)
    completed_at = models.DateTimeField(_("completed at"), null=True, blank=True)
    validated_by = models.ForeignKey(
        "members.Member",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="validated_steps",
        verbose_name=_("validated by"),
    )
    notes = models.TextField(_("notes"), blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("lifecycle progress")
        verbose_name_plural = _("lifecycle progress")
        ordering = ["step_order", "id"]
        indexes = [
            models.Index(fields=["is_complete"], name="idx_substep_is_complete"),
            models.Index(fields=["subsystem", "step_order"], name="idx_substep_sub_order"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["subsystem", "lifecycle_step"], name="uq_substep_progress_subsystem_step"
            ),
            models.UniqueConstraint(
                fields=["subsystem", "step_order"],
                condition=Q(step_order__gt=0),
                name="uq_substep_progress_sub_order",
            ),
        ]

    def save(self, *args, **kwargs):
        # Auto-populate step_order from the linked LifecycleStep when not explicitly supplied.
        if (not self.step_order or self.step_order <= 0) and self.lifecycle_step_id:
            self.step_order = max(1, int(self.lifecycle_step.step_order or 1))
        super().save(*args, **kwargs)

    @property
    def effective_is_validation_step(self) -> bool:
        if self.is_validation_step_override is not None:
            return bool(self.is_validation_step_override)
        return bool(self.lifecycle_step.is_validation_step or self.lifecycle_step.requires_validation)

    def __str__(self):
        return f"{self.subsystem} - {self.lifecycle_step}"


class MemberSubsystem(models.Model):
    """Table name kept close to the SQL schema's member_subsystem."""

    subsystem = models.ForeignKey(
        Subsystem, on_delete=models.CASCADE, related_name="member_assignments", verbose_name=_("subsystem")
    )
    member = models.ForeignKey(
        "members.Member",
        on_delete=models.PROTECT,
        related_name="subsystem_assignments",
        verbose_name=_("member"),
    )
    member_level = models.CharField(_("member level"), max_length=10, choices=MemberLevel.choices)
    start_date = models.DateField(_("start date"), null=True, blank=True)
    end_date = models.DateField(_("end date"), null=True, blank=True)  # NULL = currently active
    note = models.CharField(_("note"), max_length=255, blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    class Meta:
        verbose_name = _("subsystem assignment")
        verbose_name_plural = _("subsystem assignments")
        indexes = [
            models.Index(fields=["end_date"], name="idx_membersubsystem_end_date"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["subsystem", "member", "start_date"],
                name="uq_membersubsystem_subsystem_member_start",
            ),
            models.UniqueConstraint(
                fields=["subsystem", "member"],
                condition=Q(end_date__isnull=True),
                name="uq_membersubsystem_active_sub_member",
            ),
            models.CheckConstraint(
                condition=Q(end_date__isnull=True)
                | Q(start_date__isnull=True)
                | Q(end_date__gte=F("start_date")),
                name="ck_membersubsystem_dates",
            ),
        ]

    @property
    def is_active(self) -> bool:
        return self.end_date is None

    def __str__(self):
        return f"{self.member} - {self.subsystem}"
