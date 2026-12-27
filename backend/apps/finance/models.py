from decimal import Decimal, ROUND_HALF_UP

from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import F, Q
from django.utils import timezone
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy

from apps.purchasing.models import Currency


class SponsorshipStatus(models.TextChoices):
    # Context: stage of the sponsor pipeline (French: le sponsor, masculine); "Confirmed" is
    # feminine for a reservation.
    PROSPECT = "prospect", pgettext_lazy("sponsorship status", "Prospect")
    CONTACTED = "contacted", pgettext_lazy("sponsorship status", "Contacted")
    NEGOTIATING = "negotiating", pgettext_lazy("sponsorship status", "Negotiating")
    CONFIRMED = "confirmed", pgettext_lazy("sponsorship status", "Confirmed")
    RECEIVED = "received", pgettext_lazy("sponsorship status", "Received")
    ENDED = "ended", pgettext_lazy("sponsorship status", "Ended")
    # Not chosen any more since 27/12/2026: kept for the sponsors saved with it.
    DECLINED = "declined", pgettext_lazy("sponsorship status", "Declined")


class SponsorshipType(models.TextChoices):
    """What a sponsor gives; it may give several of them."""

    FINANCES = "finances", pgettext_lazy("sponsorship type", "Finances")
    MATERIAL = "material", pgettext_lazy("sponsorship type", "Material")
    SOFTWARE = "software", pgettext_lazy("sponsorship type", "Software licence")
    SERVICE = "service", pgettext_lazy("sponsorship type", "Service")
    EXPERTISE = "expertise", pgettext_lazy("sponsorship type", "Expertise and network")


class ExpenseCategory(models.TextChoices):
    """What the money went to. "Purchase" is the expense of a delivered order (apps/finance/budgets.py);
    the others are entered by hand by the finance managers."""

    PURCHASE = "purchase", pgettext_lazy("expense category", "Purchase")
    REGISTRATION = "registration", pgettext_lazy("expense category", "Registration")
    TRANSPORT = "transport", pgettext_lazy("expense category", "Transport")
    ACCOMMODATION = "accommodation", pgettext_lazy("expense category", "Accommodation")
    COMMUNICATION = "communication", pgettext_lazy("expense category", "Communication")
    TOOLING = "tooling", pgettext_lazy("expense category", "Tooling")
    OTHER = "other", pgettext_lazy("expense category", "Other")


class Budget(models.Model):
    org_unit = models.ForeignKey(
        "members.OrgUnit", on_delete=models.PROTECT, related_name="budgets",
        verbose_name=_("organisational unit"),
    )
    fiscal_year = models.CharField(_("fiscal year"), max_length=20)
    allocated_amount = models.DecimalField(_("allocated amount"), max_digits=12, decimal_places=2, default=0)
    # Where the money comes from, what it is for. The demo's budgets start with "[DEMO]".
    notes = models.TextField(_("notes"), blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("budget")
        verbose_name_plural = _("budgets")
        constraints = [
            models.UniqueConstraint(fields=["org_unit", "fiscal_year"], name="uq_budget_org_unit_year"),
            models.CheckConstraint(condition=Q(allocated_amount__gte=0), name="ck_budget_allocated_amount"),
        ]

    def __str__(self):
        return f"{self.org_unit.name} - {self.fiscal_year}"


class Expense(models.Model):
    # Empty for the expense of an order whose unit has no budget that year: "to impute" by the
    # finance managers (apps/finance/budgets.py).
    budget = models.ForeignKey(
        Budget, null=True, blank=True, on_delete=models.PROTECT, related_name="expenses", verbose_name=_("budget")
    )
    purchase_order = models.ForeignKey(
        "purchasing.PurchaseOrder", null=True, blank=True,
        on_delete=models.PROTECT, related_name="expenses", verbose_name=_("purchase order"),
    )
    invoice = models.ForeignKey(
        "purchasing.Invoice", null=True, blank=True,
        on_delete=models.PROTECT, related_name="expenses", verbose_name=_("invoice"),
    )
    amount = models.DecimalField(_("amount"), max_digits=12, decimal_places=2)
    category = models.CharField(
        _("category"), max_length=150, choices=ExpenseCategory.choices, default=ExpenseCategory.OTHER
    )
    description = models.TextField(_("description"), blank=True)
    recorded_by = models.ForeignKey(
        "members.Member", on_delete=models.PROTECT, related_name="recorded_expenses", verbose_name=_("recorded by")
    )
    # Day the money was spent: today by default, editable for receipts entered later.
    recorded_at = models.DateField(_("expense date"), default=timezone.localdate)
    is_voided = models.BooleanField(_("voided"), default=False)
    voided_at = models.DateTimeField(_("voided at"), null=True, blank=True)
    voided_by = models.ForeignKey(
        "members.Member", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="voided_expenses", verbose_name=_("voided by"),
    )
    void_reason = models.TextField(_("void reason"), blank=True, default="")
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    class Meta:
        verbose_name = _("expense")
        verbose_name_plural = _("expenses")
        indexes = [models.Index(fields=["recorded_at"], name="idx_expense_recorded_at")]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gte=0), name="ck_expense_amount"),
            # Only the expense of an order may wait for its budget.
            models.CheckConstraint(
                condition=Q(budget__isnull=False) | Q(purchase_order__isnull=False), name="ck_expense_budget_or_order"
            ),
            models.UniqueConstraint(
                fields=["purchase_order"], condition=Q(purchase_order__isnull=False), name="uq_expense_one_per_order"
            ),
        ]

    def __str__(self):
        return f"{self.amount} - {self.get_category_display() or gettext('expense')}"


class FinanceAuditLog(models.Model):
    """Append-only audit trail for financial accounting mutations (budgets, expenses, voids, invoices)."""

    actor = models.ForeignKey(
        "members.Member", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="finance_audit_logs", verbose_name=_("actor"),
    )
    action = models.CharField(_("action"), max_length=50)
    entity_type = models.CharField(_("entity type"), max_length=50)
    entity_id = models.PositiveBigIntegerField(_("entity id"))
    before_json = models.JSONField(_("before"), default=dict, blank=True)
    after_json = models.JSONField(_("after"), default=dict, blank=True)
    reason = models.TextField(_("reason"), blank=True, default="")
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    class Meta:
        verbose_name = _("finance audit log")
        verbose_name_plural = _("finance audit logs")
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["entity_type", "entity_id", "-created_at"], name="idx_fin_audit_entity"),
        ]

    def __str__(self):
        return f"{self.action} {self.entity_type}#{self.entity_id}"


class SponsorPack(models.Model):
    """What the team offers for a level of support, named after an engine. Five are created by a migration, with
    nothing else than their name: Operations and the admins fill them, and may add others after them."""

    # Never removed.
    FIRST_CODES = ("I4", "V6", "V8", "V10", "V12")

    code = models.CharField(_("code"), max_length=20, unique=True)
    position = models.PositiveSmallIntegerField(_("position"), unique=True)
    # Empty: not decided yet.
    minimum_value = models.DecimalField(
        _("minimum value"), max_digits=12, decimal_places=2, null=True, blank=True
    )
    currency = models.CharField(_("currency"), max_length=3, choices=Currency.choices, default=Currency.DZD)
    benefits = models.TextField(_("what the sponsor receives"), blank=True)
    notes = models.TextField(_("notes"), blank=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("sponsor pack")
        verbose_name_plural = _("sponsor packs")
        ordering = ["position"]
        constraints = [
            models.CheckConstraint(
                condition=Q(minimum_value__isnull=True) | Q(minimum_value__gte=0), name="ck_sponsor_pack_value"
            ),
        ]

    def __str__(self):
        return self.code


class Sponsorship(models.Model):
    """A company that supports the team, or may. What it gives is worth `amount` (the money) + `estimated_value`
    (the rest: material, licences, services…), both in `currency`: neither repeats the other."""

    sponsor_name = models.CharField(_("sponsor name"), max_length=255)
    # Empty on the sponsors saved before 27/12/2026 that gave something else than money: to fill in.
    types = ArrayField(
        models.CharField(max_length=20, choices=SponsorshipType.choices), verbose_name=_("types"),
        default=list, blank=True,
    )
    pack = models.ForeignKey(
        SponsorPack, null=True, blank=True, on_delete=models.PROTECT, related_name="sponsorships",
        verbose_name=_("pack"),
    )
    amount = models.DecimalField(
        _("amount"), max_digits=12, decimal_places=2, null=True, blank=True, help_text=_("The money only.")
    )
    in_kind_description = models.TextField(_("in-kind contribution"), blank=True)
    estimated_value = models.DecimalField(
        _("estimated value"), max_digits=12, decimal_places=2, null=True, blank=True,
        help_text=_("Of what is not money."),
    )
    currency = models.CharField(_("currency"), max_length=3, choices=Currency.choices, default=Currency.DZD)
    contact_name = models.CharField(_("contact name"), max_length=150, blank=True)
    contact_email = models.EmailField(_("contact email"), blank=True)
    contact_phone = models.CharField(_("contact phone"), max_length=50, blank=True)
    status = models.CharField(
        _("status"), max_length=20, choices=SponsorshipStatus.choices, default=SponsorshipStatus.PROSPECT
    )
    managed_by = models.ForeignKey(
        "members.Member", null=True, blank=True,
        on_delete=models.PROTECT, related_name="sponsorships", verbose_name=_("managed by"),
    )
    # Someone without an account in the ERP (a former member, a teacher…), instead of `managed_by`.
    managed_by_name = models.CharField(_("managed by (outside the ERP)"), max_length=150, blank=True)
    # The projects it supports: a mention, its value is not shared out between them.
    projects = models.ManyToManyField(
        "projects.Project", blank=True, related_name="sponsorships", verbose_name=_("projects")
    )
    # What was agreed on both sides, and any remark.
    notes = models.TextField(_("notes"), blank=True)
    # Day of the agreement: it counts in the confirmed total of that budget year.
    confirmed_at = models.DateField(_("confirmation date"), null=True, blank=True)
    agreement_ends_at = models.DateField(_("end of the agreement"), null=True, blank=True)
    # Who follows the sponsor is reminded that day (apps/communication/notify.py sponsor_reminders).
    next_follow_up_at = models.DateField(_("next follow-up"), null=True, blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("sponsorship")
        verbose_name_plural = _("sponsorships")
        indexes = [models.Index(fields=["status"], name="idx_sponsorship_status")]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__isnull=True) | Q(amount__gte=0), name="ck_sponsorship_amount"
            ),
            models.CheckConstraint(
                condition=Q(estimated_value__isnull=True) | Q(estimated_value__gte=0),
                name="ck_sponsorship_estimated_value",
            ),
            models.CheckConstraint(
                condition=(
                    Q(agreement_ends_at__isnull=True) | Q(confirmed_at__isnull=True)
                    | Q(agreement_ends_at__gte=F("confirmed_at"))
                ),
                name="ck_sponsorship_dates",
            ),
            models.CheckConstraint(
                condition=Q(managed_by__isnull=True) | Q(managed_by_name=""), name="ck_sponsorship_one_manager"
            ),
        ]

    def __str__(self):
        return self.sponsor_name


class BudgetBlockCode(models.TextChoices):
    FS_IC_EV = "fs_ic_ev", _("Formula Student IC + EV")
    MATE_ROV = "mate_rov", _("MATE ROV Pioneer")


class BudgetSubBlock(models.TextChoices):
    NONE = "", _("—")
    ROV = "rov", _("ROV (vehicle + 48V electrical + station)")
    FLOTTEUR = "flotteur", _("Vertical profiling float (MATE Floats)")
    EXCELLENCE = "excellence", _("Excellence (spares, prototype, 3D printing)")


class BudgetPriority(models.TextChoices):
    P1 = "P1", _("P1")
    P2 = "P2", _("P2")


class BudgetSponsorshipStatus(models.TextChoices):
    SECURED_FILE = "secured_file", _("Secured (file provided)")
    SECURED = "secured", _("Secured")
    ESTIMATE = "estimate", _("Estimate")
    UNSECURED = "unsecured", _("Unsecured")
    TO_FUND = "to_fund", _("To fund")
    TO_BUILD = "to_build", _("To manufacture")
    TO_CONFIRM = "to_confirm", _("To confirm")


SECURED_BUDGET_STATUSES = frozenset(
    {BudgetSponsorshipStatus.SECURED_FILE, BudgetSponsorshipStatus.SECURED}
)


class BudgetBlock(models.Model):
    """Top-level block of a season's procurement budget plan (e.g. Formula Student IC+EV vs MATE ROV Pioneer)."""

    season = models.ForeignKey(
        "task_management.Season",
        on_delete=models.PROTECT,
        related_name="budget_blocks",
        verbose_name=_("season"),
    )
    code = models.SlugField(_("code"), max_length=50)
    name = models.CharField(_("name"), max_length=200)
    subtitle = models.CharField(_("subtitle"), max_length=255, blank=True, default="")
    project = models.ForeignKey(
        "projects.Project",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="budget_blocks",
        verbose_name=_("project"),
    )
    position = models.PositiveIntegerField(_("position"), default=1)
    contingency_rate = models.DecimalField(
        _("contingency rate"),
        max_digits=5,
        decimal_places=4,
        default=Decimal("0.0000"),
    )
    contingency_category = models.CharField(
        _("contingency category"), max_length=120, blank=True, default="Imprévus"
    )
    contingency_label = models.CharField(
        _("contingency label"), max_length=200, blank=True, default=""
    )
    contingency_description = models.TextField(
        _("contingency description"), blank=True, default=""
    )
    contingency_priority = models.CharField(
        _("contingency priority"),
        max_length=2,
        choices=BudgetPriority.choices,
        default=BudgetPriority.P1,
    )
    contingency_status = models.CharField(
        _("contingency status"),
        max_length=20,
        choices=BudgetSponsorshipStatus.choices,
        default=BudgetSponsorshipStatus.UNSECURED,
    )
    notes = models.TextField(_("notes"), blank=True, default="")
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("budget block")
        verbose_name_plural = _("budget blocks")
        ordering = ["position", "id"]
        constraints = [
            models.UniqueConstraint(fields=["season", "code"], name="uq_budget_block_season_code"),
            models.CheckConstraint(
                condition=Q(contingency_rate__gte=0) & Q(contingency_rate__lte=1),
                name="ck_budget_block_contingency_rate",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.code})"


class BudgetItem(models.Model):
    """Detailed procurement budget line item (in Algerian Dinars, DA).
    `total_cost` is always computed server-side: quantity * unit_price + delivery_fee."""

    block = models.ForeignKey(
        BudgetBlock,
        on_delete=models.PROTECT,
        related_name="items",
        verbose_name=_("budget block"),
    )
    project = models.ForeignKey(
        "projects.Project",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="budget_items",
        verbose_name=_("project"),
    )
    sub_block = models.CharField(
        _("sub-block"),
        max_length=20,
        choices=BudgetSubBlock.choices,
        blank=True,
        default=BudgetSubBlock.NONE,
    )
    position = models.PositiveIntegerField(_("position"), default=1)
    source_row = models.PositiveIntegerField(_("source row"), null=True, blank=True)
    category = models.CharField(_("category"), max_length=150)
    name = models.CharField(_("name"), max_length=255)
    description = models.TextField(_("description"), blank=True, default="")
    quantity = models.DecimalField(
        _("quantity"),
        max_digits=12,
        decimal_places=2,
        default=Decimal("1.00"),
    )
    unit_price = models.DecimalField(
        _("unit price"),
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    delivery_fee = models.DecimalField(
        _("delivery fee"),
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    total_cost = models.DecimalField(
        _("total cost"),
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
        editable=False,
    )
    supplier = models.CharField(_("supplier"), max_length=500, blank=True, default="")
    supplier_ref = models.ForeignKey(
        "purchasing.Supplier",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="budget_items",
        verbose_name=_("linked supplier"),
    )
    priority = models.CharField(
        _("priority"),
        max_length=2,
        choices=BudgetPriority.choices,
        default=BudgetPriority.P1,
    )
    status = models.CharField(
        _("status"),
        max_length=20,
        choices=BudgetSponsorshipStatus.choices,
        default=BudgetSponsorshipStatus.UNSECURED,
    )
    status_raw = models.CharField(_("raw status"), max_length=120, blank=True, default="")
    # Who pays for this line or gives it: one sponsor at most. Only a mention: neither the cost of the line nor the
    # value of the sponsor changes.
    sponsorship = models.ForeignKey(
        Sponsorship,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="budget_items",
        verbose_name=_("sponsor"),
    )
    photo_url = models.TextField(_("photo URL"), null=True, blank=True)
    photo_path = models.CharField(_("photo path"), max_length=500, null=True, blank=True)
    notes = models.TextField(_("notes"), blank=True, default="")
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("budget item")
        verbose_name_plural = _("budget items")
        ordering = ["block__position", "position", "id"]
        indexes = [
            models.Index(fields=["block", "position"], name="idx_bitem_block_pos"),
            models.Index(fields=["block", "sub_block"], name="idx_bitem_block_sub"),
            models.Index(fields=["project"], name="idx_bitem_project"),
            models.Index(fields=["category"], name="idx_bitem_category"),
            models.Index(fields=["priority"], name="idx_bitem_priority"),
            models.Index(fields=["status"], name="idx_bitem_status"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["block", "source_row"],
                condition=Q(source_row__isnull=False),
                name="uq_bitem_block_source_row",
            ),
            models.CheckConstraint(condition=Q(quantity__gt=0), name="ck_bitem_qty_gt_0"),
            models.CheckConstraint(
                condition=Q(unit_price__gte=0), name="ck_bitem_unit_price_gte_0"
            ),
            models.CheckConstraint(
                condition=Q(delivery_fee__gte=0), name="ck_bitem_delivery_fee_gte_0"
            ),
            models.CheckConstraint(
                condition=Q(total_cost__gte=0), name="ck_bitem_total_cost_gte_0"
            ),
        ]

    @staticmethod
    def compute_total(
        quantity: Decimal, unit_price: Decimal, delivery_fee: Decimal
    ) -> Decimal:
        q = Decimal(str(quantity))
        u = Decimal(str(unit_price))
        d = Decimal(str(delivery_fee))
        return (q * u + d).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def save(self, *args, **kwargs):
        self.total_cost = self.compute_total(self.quantity, self.unit_price, self.delivery_fee)
        if kwargs.get("update_fields") is not None:
            uf = set(kwargs["update_fields"])
            if uf & {"quantity", "unit_price", "delivery_fee"}:
                uf.add("total_cost")
                kwargs["update_fields"] = list(uf)
        super().save(*args, **kwargs)

    @property
    def is_secured(self) -> bool:
        return self.status in SECURED_BUDGET_STATUSES

    def __str__(self):
        return f"[{self.block.code} #{self.position}] {self.name}"
