from decimal import Decimal

from django.db import models
from django.db.models import F, Q
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _


class BomExportRenderer(models.TextChoices):
    FS_COST_PDF = "fs_cost_pdf", _("Formula Student Cost & Carbon PDF")
    GENERIC_PDF = "generic_pdf", _("Generic Technical / Project BOM PDF")


class BomStatus(models.TextChoices):
    DRAFT = "draft", _("Draft")
    IN_REVIEW = "in_review", _("In review")
    APPROVED = "approved", _("Approved")
    SUPERSEDED = "superseded", _("Superseded")
    ARCHIVED = "archived", _("Archived")


class MakeOrBuy(models.TextChoices):
    BOUGHT = "b", _("Bought")
    MADE = "m", _("Made")


class CostItemType(models.TextChoices):
    PROCESS = "P", _("Process")
    MATERIAL = "M", _("Material")
    FASTENER = "F", _("Fastener")
    TOOLING = "T", _("Tooling")


class BomCurrency(models.TextChoices):
    EUR = "EUR", _("Euro (€)")
    GBP = "GBP", _("British Pound (£)")
    USD = "USD", _("US Dollar ($)")
    DZD = "DZD", _("Algerian Dinar (DZD)")


class BomUnit(models.TextChoices):
    PCS = "pcs", _("Pieces")
    KG = "kg", _("Kilograms")
    G = "g", _("Grams")
    M = "m", _("Meters")
    MM = "mm", _("Millimeters")
    M2 = "m2", _("Square meters")
    L = "L", _("Liters")
    H = "h", _("Hours")
    MIN = "min", _("Minutes")
    SET = "set", _("Set")


class BomTemplate(models.Model):
    """
    Reusable structural blueprint for Bills of Materials across projects.
    Allows Formula Student (fs_cost_bom_v1) and future ROV / Club / custom projects
    (generic_bom_v1 or newly registered templates) to configure features, default sections,
    and PDF export renderers without schema migrations.
    """

    code = models.SlugField(_("code"), max_length=100, unique=True)
    name = models.CharField(_("name"), max_length=150)
    description = models.TextField(_("description"), blank=True, default="")
    export_renderer = models.CharField(
        _("export renderer"),
        max_length=50,
        choices=BomExportRenderer.choices,
        default=BomExportRenderer.GENERIC_PDF,
    )
    default_currency = models.CharField(
        _("default currency"),
        max_length=10,
        choices=BomCurrency.choices,
        default=BomCurrency.EUR,
    )
    enable_make_buy = models.BooleanField(_("enable make/buy"), default=True)
    enable_pmft_breakdown = models.BooleanField(_("enable P/M/F/T breakdown"), default=True)
    enable_carbon_footprint = models.BooleanField(_("enable carbon footprint"), default=False)
    enable_cover_page = models.BooleanField(_("enable cover page"), default=True)
    default_sections_json = models.JSONField(_("default sections"), default=list, blank=True)
    is_system_seeded = models.BooleanField(_("system seeded"), default=False)
    is_active = models.BooleanField(_("active"), default=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("BOM template")
        verbose_name_plural = _("BOM templates")
        ordering = ["name", "id"]
        indexes = [
            models.Index(fields=["is_active"], name="idx_bom_tpl_active"),
        ]

    def __str__(self):
        return f"{self.name} ({self.code})"


class BomRateCatalogItem(models.Model):
    """
    Reusable P/M/F/T (Process / Material / Fastener / Tooling) cost & carbon rate library.
    NULL project = global reusable library; non-null project = project-specific override/rate.
    """

    code = models.SlugField(_("code"), max_length=100, null=True, blank=True)
    project = models.ForeignKey(
        "projects.Project",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="bom_rate_catalog_items",
        verbose_name=_("project"),
    )
    item_type = models.CharField(_("item type"), max_length=1, choices=CostItemType.choices)
    name = models.CharField(_("name"), max_length=150)
    default_unit = models.CharField(
        _("default unit"),
        max_length=20,
        choices=BomUnit.choices,
        default=BomUnit.PCS,
    )
    default_unit_cost = models.DecimalField(
        _("default unit cost"), max_digits=16, decimal_places=6, null=True, blank=True
    )
    currency = models.CharField(
        _("currency"),
        max_length=10,
        choices=BomCurrency.choices,
        default=BomCurrency.EUR,
    )
    default_unit_carbon_kg = models.DecimalField(
        _("default unit carbon (kg CO2e)"), max_digits=12, decimal_places=6, null=True, blank=True
    )
    default_cost_comment = models.CharField(_("default cost comment"), max_length=255, blank=True, default="")
    default_carbon_comment = models.CharField(_("default carbon comment"), max_length=255, blank=True, default="")
    is_active = models.BooleanField(_("active"), default=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("BOM rate catalog item")
        verbose_name_plural = _("BOM rate catalog items")
        ordering = ["item_type", "name", "id"]
        indexes = [
            models.Index(fields=["project", "item_type", "is_active"], name="idx_bom_rate_proj_type"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["code"],
                condition=Q(project__isnull=True, code__isnull=False),
                name="uq_bom_rate_global_code",
            ),
            models.UniqueConstraint(
                fields=["project", "code"],
                condition=Q(project__isnull=False, code__isnull=False),
                name="uq_bom_rate_proj_code",
            ),
            models.CheckConstraint(
                condition=Q(default_unit_cost__isnull=True) | Q(default_unit_cost__gte=0),
                name="ck_bom_rate_unit_cost_gte_0",
            ),
            models.CheckConstraint(
                condition=Q(default_unit_carbon_kg__isnull=True) | Q(default_unit_carbon_kg__gte=0),
                name="ck_bom_rate_unit_carbon_gte_0",
            ),
        ]

    def __str__(self):
        return f"[{self.item_type}] {self.name}"


class BomDocument(models.Model):
    """
    Versioned Bill of Materials document belonging to a Project (r1, r2, ...).
    Editable strictly while status == 'draft'; once approved it becomes an immutable snapshot.
    """

    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.PROTECT,
        related_name="boms",
        verbose_name=_("project"),
    )
    template = models.ForeignKey(
        BomTemplate,
        on_delete=models.PROTECT,
        related_name="documents",
        verbose_name=_("template"),
    )
    code = models.SlugField(_("code"), max_length=100)
    title = models.CharField(_("title"), max_length=255)
    revision_number = models.PositiveIntegerField(_("revision number"), default=1)
    previous_revision = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="next_revisions",
        verbose_name=_("previous revision"),
    )
    status = models.CharField(
        _("status"),
        max_length=20,
        choices=BomStatus.choices,
        default=BomStatus.DRAFT,
    )
    currency = models.CharField(
        _("currency"),
        max_length=10,
        choices=BomCurrency.choices,
        default=BomCurrency.EUR,
    )
    metadata = models.JSONField(_("metadata"), default=dict, blank=True)
    cover_image = models.FileField(_("cover image"), upload_to="bom/covers/", null=True, blank=True)
    competition_logo = models.FileField(_("competition logo"), upload_to="bom/logos/", null=True, blank=True)
    total_cost = models.DecimalField(
        _("total cost"), max_digits=18, decimal_places=6, default=Decimal("0.000000")
    )
    total_carbon_kg = models.DecimalField(
        _("total carbon (kg CO2e)"), max_digits=14, decimal_places=6, default=Decimal("0.000000")
    )
    created_by = models.ForeignKey(
        "members.Member",
        on_delete=models.PROTECT,
        related_name="created_boms",
        verbose_name=_("created by"),
    )
    submitted_by = models.ForeignKey(
        "members.Member",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="submitted_boms",
        verbose_name=_("submitted by"),
    )
    submitted_at = models.DateTimeField(_("submitted at"), null=True, blank=True)
    approved_by = models.ForeignKey(
        "members.Member",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="approved_boms",
        verbose_name=_("approved by"),
    )
    approved_at = models.DateTimeField(_("approved at"), null=True, blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("BOM document")
        verbose_name_plural = _("BOM documents")
        ordering = ["-updated_at", "-id"]
        indexes = [
            models.Index(fields=["project", "status"], name="idx_bom_doc_proj_status"),
            models.Index(fields=["project", "code", "revision_number"], name="idx_bom_doc_proj_code_rev"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["project", "code", "revision_number"],
                name="uq_bom_doc_proj_code_rev",
            ),
            models.CheckConstraint(
                condition=Q(revision_number__gte=1),
                name="ck_bom_doc_rev_gte_1",
            ),
            models.CheckConstraint(
                condition=Q(total_cost__gte=0),
                name="ck_bom_doc_total_cost_gte_0",
            ),
            models.CheckConstraint(
                condition=Q(total_carbon_kg__gte=0),
                name="ck_bom_doc_total_carbon_gte_0",
            ),
            models.CheckConstraint(
                condition=~Q(previous_revision=F("id")),
                name="ck_bom_doc_not_own_prev",
            ),
        ]

    @property
    def revision_label(self) -> str:
        return f"r{self.revision_number}"

    def save(self, *args, **kwargs):
        if not self.code:
            base = slugify(self.title)[:90] or f"bom-{self.project_id}"
            self.code = base
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title} ({self.revision_label})"


class BomSection(models.Model):
    """
    Level 1 BOM grouping (e.g., FSUK System BR / FR / DR / EN / EL / MS / ST / SU / WT,
    or custom sections on Generic / ROV / Club projects).
    Intentionally decoupled from OrgUnit because FSUK's 9 systems map many-to-many with
    ENP's 5 engineering departments.
    """

    bom = models.ForeignKey(
        BomDocument,
        on_delete=models.CASCADE,
        related_name="sections",
        verbose_name=_("BOM document"),
    )
    code = models.CharField(_("code"), max_length=20)
    name = models.CharField(_("name"), max_length=150)
    color_hex = models.CharField(_("color hex"), max_length=7, default="#7FA6D6")
    sort_order = models.PositiveIntegerField(_("sort order"), default=1)
    total_cost = models.DecimalField(
        _("total cost"), max_digits=18, decimal_places=6, default=Decimal("0.000000")
    )
    total_carbon_kg = models.DecimalField(
        _("total carbon (kg CO2e)"), max_digits=14, decimal_places=6, default=Decimal("0.000000")
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("BOM section")
        verbose_name_plural = _("BOM sections")
        ordering = ["sort_order", "id"]
        indexes = [
            models.Index(fields=["bom", "sort_order"], name="idx_bom_sec_bom_order"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["bom", "code"],
                name="uq_bom_sec_bom_code",
            ),
            models.CheckConstraint(
                condition=Q(total_cost__gte=0),
                name="ck_bom_sec_cost_gte_0",
            ),
            models.CheckConstraint(
                condition=Q(total_carbon_kg__gte=0),
                name="ck_bom_sec_carbon_gte_0",
            ),
        ]

    def __str__(self):
        return f"{self.code} — {self.name}"


class BomAssembly(models.Model):
    """
    Level 2 BOM grouping (e.g., Brake Lines [0004], Fuel Tank [0032], Front Uprights [0109]).
    Carries optional owner_org_unit & subsystem FKs for department/engineer scoped collaboration.
    """

    section = models.ForeignKey(
        BomSection,
        on_delete=models.CASCADE,
        related_name="assemblies",
        verbose_name=_("section"),
    )
    code = models.CharField(_("code"), max_length=20)
    name = models.CharField(_("name"), max_length=200)
    sort_order = models.PositiveIntegerField(_("sort order"), default=1)
    owner_org_unit = models.ForeignKey(
        "members.OrgUnit",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="bom_assemblies",
        verbose_name=_("owning organisational unit"),
    )
    subsystem = models.ForeignKey(
        "subsystems.Subsystem",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="bom_assemblies",
        verbose_name=_("subsystem"),
    )
    total_cost = models.DecimalField(
        _("total cost"), max_digits=18, decimal_places=6, default=Decimal("0.000000")
    )
    total_carbon_kg = models.DecimalField(
        _("total carbon (kg CO2e)"), max_digits=14, decimal_places=6, default=Decimal("0.000000")
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("BOM assembly")
        verbose_name_plural = _("BOM assemblies")
        ordering = ["sort_order", "id"]
        indexes = [
            models.Index(fields=["section", "sort_order"], name="idx_bom_asm_sec_order"),
            models.Index(fields=["owner_org_unit"], name="idx_bom_asm_org_unit"),
            models.Index(fields=["subsystem"], name="idx_bom_asm_subsystem"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["section", "code"],
                name="uq_bom_asm_sec_code",
            ),
            models.CheckConstraint(
                condition=Q(total_cost__gte=0),
                name="ck_bom_asm_cost_gte_0",
            ),
            models.CheckConstraint(
                condition=Q(total_carbon_kg__gte=0),
                name="ck_bom_asm_carbon_gte_0",
            ),
        ]

    def __str__(self):
        return f"{self.section.code}-{self.code} {self.name}"


class BomLine(models.Model):
    """
    Level 3 BOM row representing a single Bought ('b') or Made ('m') part inside an assembly.
    For Bought parts: unit_cost & unit_carbon_kg are user-entered leaf values (nullable when TBD).
    For Made parts: unit_cost & unit_carbon_kg are automatically derived from child BomCostItem rows
    (representing inputs per 1 parent unit), and extended totals = quantity * unit_cost/carbon.
    """

    assembly = models.ForeignKey(
        BomAssembly,
        on_delete=models.CASCADE,
        related_name="lines",
        verbose_name=_("assembly"),
    )
    line_code = models.CharField(_("line code"), max_length=50, blank=True, default="")
    sequence_number = models.PositiveIntegerField(_("sequence number"), default=1)
    name = models.CharField(_("name"), max_length=255)
    make_or_buy = models.CharField(
        _("make or buy"),
        max_length=1,
        choices=MakeOrBuy.choices,
        default=MakeOrBuy.BOUGHT,
    )
    comments = models.TextField(_("comments"), blank=True, default="")
    quantity = models.DecimalField(
        _("quantity"), max_digits=12, decimal_places=4, default=Decimal("1.0000")
    )
    unit = models.CharField(
        _("unit"),
        max_length=20,
        choices=BomUnit.choices,
        default=BomUnit.PCS,
    )
    unit_cost = models.DecimalField(
        _("unit cost"), max_digits=16, decimal_places=6, null=True, blank=True
    )
    cost_comments = models.CharField(_("cost comments"), max_length=255, blank=True, default="")
    unit_carbon_kg = models.DecimalField(
        _("unit carbon (kg CO2e)"), max_digits=12, decimal_places=6, null=True, blank=True
    )
    carbon_comments = models.CharField(_("carbon comments"), max_length=255, blank=True, default="")
    extended_cost = models.DecimalField(
        _("extended cost"), max_digits=18, decimal_places=6, default=Decimal("0.000000")
    )
    extended_carbon_kg = models.DecimalField(
        _("extended carbon (kg CO2e)"), max_digits=14, decimal_places=6, default=Decimal("0.000000")
    )
    catalog_part = models.ForeignKey(
        "purchasing.Part",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="bom_lines",
        verbose_name=_("catalog part"),
    )
    owner_org_unit = models.ForeignKey(
        "members.OrgUnit",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="bom_lines",
        verbose_name=_("owning organisational unit"),
    )
    subsystem = models.ForeignKey(
        "subsystems.Subsystem",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="bom_lines",
        verbose_name=_("subsystem"),
    )
    needs_review = models.BooleanField(_("needs review"), default=False)
    review_note = models.CharField(_("review note"), max_length=255, blank=True, default="")
    created_by = models.ForeignKey(
        "members.Member",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_bom_lines",
        verbose_name=_("created by"),
    )
    updated_by = models.ForeignKey(
        "members.Member",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="updated_bom_lines",
        verbose_name=_("updated by"),
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("BOM line")
        verbose_name_plural = _("BOM lines")
        ordering = ["sequence_number", "id"]
        indexes = [
            models.Index(fields=["assembly", "sequence_number"], name="idx_bom_line_asm_seq"),
            models.Index(fields=["make_or_buy"], name="idx_bom_line_mb"),
            models.Index(fields=["catalog_part"], name="idx_bom_line_cat_part"),
            models.Index(fields=["line_code"], name="idx_bom_line_code"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gt=0),
                name="ck_bom_line_qty_gt_0",
            ),
            models.CheckConstraint(
                condition=Q(unit_cost__isnull=True) | Q(unit_cost__gte=0),
                name="ck_bom_line_unit_cost_gte_0",
            ),
            models.CheckConstraint(
                condition=Q(unit_carbon_kg__isnull=True) | Q(unit_carbon_kg__gte=0),
                name="ck_bom_line_unit_carbon_gte_0",
            ),
            models.CheckConstraint(
                condition=Q(extended_cost__gte=0),
                name="ck_bom_line_ext_cost_gte_0",
            ),
            models.CheckConstraint(
                condition=Q(extended_carbon_kg__gte=0),
                name="ck_bom_line_ext_carbon_gte_0",
            ),
        ]

    def __str__(self):
        prefix = f"{self.line_code} " if self.line_code else ""
        return f"{prefix}{self.name}"


class BomCostItem(models.Model):
    """
    Level 4 P/M/F/T (Process / Material / Fastener / Tooling) manufacturing breakdown row
    belonging exclusively to a Made ('m') BomLine.
    Quantities always represent inputs required per 1 unit of the parent Made part.
    """

    bom_line = models.ForeignKey(
        BomLine,
        on_delete=models.CASCADE,
        related_name="cost_items",
        verbose_name=_("BOM line"),
    )
    item_code = models.CharField(_("item code"), max_length=60, blank=True, default="")
    sequence_number = models.PositiveIntegerField(_("sequence number"), default=1)
    item_type = models.CharField(_("item type"), max_length=1, choices=CostItemType.choices)
    name = models.CharField(_("name"), max_length=200)
    comments = models.TextField(_("comments"), blank=True, default="")
    quantity = models.DecimalField(
        _("quantity"), max_digits=12, decimal_places=4, default=Decimal("1.0000")
    )
    unit = models.CharField(
        _("unit"),
        max_length=20,
        choices=BomUnit.choices,
        default=BomUnit.PCS,
    )
    unit_cost = models.DecimalField(
        _("unit cost"), max_digits=16, decimal_places=6, null=True, blank=True
    )
    cost_comments = models.CharField(_("cost comments"), max_length=255, blank=True, default="")
    unit_carbon_kg = models.DecimalField(
        _("unit carbon (kg CO2e)"), max_digits=12, decimal_places=6, null=True, blank=True
    )
    carbon_comments = models.CharField(_("carbon comments"), max_length=255, blank=True, default="")
    extended_cost = models.DecimalField(
        _("extended cost"), max_digits=18, decimal_places=6, default=Decimal("0.000000")
    )
    extended_carbon_kg = models.DecimalField(
        _("extended carbon (kg CO2e)"), max_digits=14, decimal_places=6, default=Decimal("0.000000")
    )
    rate_catalog_item = models.ForeignKey(
        BomRateCatalogItem,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="cost_items",
        verbose_name=_("rate catalog item"),
    )
    catalog_part = models.ForeignKey(
        "purchasing.Part",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="bom_cost_items",
        verbose_name=_("catalog part"),
    )
    needs_review = models.BooleanField(_("needs review"), default=False)
    review_note = models.CharField(_("review note"), max_length=255, blank=True, default="")
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("BOM cost item")
        verbose_name_plural = _("BOM cost items")
        ordering = ["sequence_number", "id"]
        indexes = [
            models.Index(fields=["bom_line", "sequence_number"], name="idx_bom_ci_line_seq"),
            models.Index(fields=["item_type"], name="idx_bom_ci_type"),
            models.Index(fields=["catalog_part"], name="idx_bom_ci_cat_part"),
            models.Index(fields=["item_code"], name="idx_bom_ci_code"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gt=0),
                name="ck_bom_ci_qty_gt_0",
            ),
            models.CheckConstraint(
                condition=Q(unit_cost__isnull=True) | Q(unit_cost__gte=0),
                name="ck_bom_ci_unit_cost_gte_0",
            ),
            models.CheckConstraint(
                condition=Q(unit_carbon_kg__isnull=True) | Q(unit_carbon_kg__gte=0),
                name="ck_bom_ci_unit_carbon_gte_0",
            ),
            models.CheckConstraint(
                condition=Q(extended_cost__gte=0),
                name="ck_bom_ci_ext_cost_gte_0",
            ),
            models.CheckConstraint(
                condition=Q(extended_carbon_kg__gte=0),
                name="ck_bom_ci_ext_carbon_gte_0",
            ),
        ]

    def __str__(self):
        return f"[{self.item_type}] {self.name}"


class BomApprovalLog(models.Model):
    """Immutable audit trail of every BOM status transition and review decision."""

    bom = models.ForeignKey(
        BomDocument,
        on_delete=models.CASCADE,
        related_name="approval_logs",
        verbose_name=_("BOM document"),
    )
    from_status = models.CharField(
        _("from status"), max_length=20, choices=BomStatus.choices, null=True, blank=True
    )
    to_status = models.CharField(_("to status"), max_length=20, choices=BomStatus.choices)
    actor = models.ForeignKey(
        "members.Member",
        on_delete=models.PROTECT,
        related_name="bom_approval_logs",
        verbose_name=_("actor"),
    )
    comment = models.TextField(_("comment"), blank=True, default="")
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    class Meta:
        verbose_name = _("BOM approval log")
        verbose_name_plural = _("BOM approval logs")
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["bom", "-created_at"], name="idx_bom_log_bom_created"),
        ]

    def __str__(self):
        return f"{self.bom}: {self.from_status} -> {self.to_status}"
