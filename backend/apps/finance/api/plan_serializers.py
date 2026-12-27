"""DRF serializers for the Procurement Budget Planner (/api/finance/plan/*)."""
from __future__ import annotations

from decimal import Decimal
import ipaddress
from urllib.parse import urlparse

from django.db.models import Max
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.finance.models import (
    BudgetBlock,
    BudgetBlockCode,
    BudgetItem,
    BudgetPriority,
    BudgetSponsorshipStatus,
    BudgetSubBlock,
)
from apps.finance.services.budget_service import BudgetPhotoService
from apps.finance.access import finance_access_for
from apps.finance.services.plan_purchases import figures
from apps.finance.services.plan_seasons import is_past, next_season_year
from apps.finance.services.status_normalizer import (
    STATUS_LABELS,
    normalize_sponsorship_status,
)
from apps.projects.models import Project
from apps.purchasing.models import PurchaseStatus
from apps.task_management.models import Season


class BudgetBlockSerializer(serializers.ModelSerializer):
    project_code = serializers.CharField(source="project.code", read_only=True, allow_null=True)
    contingency_status_label = serializers.CharField(
        source="get_contingency_status_display", read_only=True
    )

    class Meta:
        model = BudgetBlock
        fields = [
            "id",
            "season",
            "code",
            "name",
            "subtitle",
            "project",
            "project_code",
            "position",
            "contingency_rate",
            "contingency_category",
            "contingency_label",
            "contingency_description",
            "contingency_priority",
            "contingency_status",
            "contingency_status_label",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "season", "code", "project_code", "contingency_status_label", "created_at", "updated_at"]

    def validate_contingency_rate(self, value: Decimal) -> Decimal:
        if value < Decimal("0") or value > Decimal("1"):
            raise serializers.ValidationError(
                "contingency_rate must be between 0 and 1 (e.g. 0.15 for 15%)."
            )
        return value


MONEY = {"max_digits": 14, "decimal_places": 2, "read_only": True}


class BudgetItemPurchaseSerializer(serializers.Serializer):
    """A purchase put on a line of the plan (never a cancelled one)."""

    id = serializers.IntegerField()
    part = serializers.CharField()
    quantity = serializers.IntegerField()
    status = serializers.ChoiceField(choices=PurchaseStatus.choices)
    ordered = serializers.DecimalField(**MONEY)
    paid = serializers.DecimalField(**MONEY)
    priced = serializers.BooleanField(help_text="False: ordered or delivered without a price, its cost is not known.")


class BudgetItemSponsorSerializer(serializers.Serializer):
    """The sponsor who pays for the line: shown to those who follow the sponsors only."""

    id = serializers.IntegerField()
    name = serializers.CharField()


class BudgetItemSerializer(serializers.ModelSerializer):
    block = serializers.SlugRelatedField(
        slug_field="code",
        queryset=BudgetBlock.objects.all(),
    )
    block_name = serializers.CharField(source="block.name", read_only=True)
    project_code = serializers.CharField(source="project.code", read_only=True, allow_null=True)
    project_name = serializers.CharField(source="project.name", read_only=True, allow_null=True)
    supplier_ref_name = serializers.CharField(source="supplier_ref.name", read_only=True, allow_null=True)
    sub_block_label = serializers.SerializerMethodField()
    status = serializers.CharField(required=False)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    is_secured = serializers.BooleanField(read_only=True)
    photo = serializers.SerializerMethodField()
    has_local_photo = serializers.SerializerMethodField()
    total_cost = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    position = serializers.IntegerField(required=False, min_value=1)
    ordered = serializers.SerializerMethodField(help_text="Its orders in progress, in dinars.")
    paid = serializers.SerializerMethodField(help_text="Its delivered orders, in dinars.")
    left = serializers.SerializerMethodField(help_text="Planned - ordered - paid; below zero when it is exceeded.")
    purchases = serializers.SerializerMethodField()
    sponsor = serializers.SerializerMethodField()

    class Meta:
        model = BudgetItem
        fields = [
            "id",
            "block",
            "block_name",
            "project",
            "project_code",
            "project_name",
            "sub_block",
            "sub_block_label",
            "position",
            "source_row",
            "category",
            "name",
            "description",
            "quantity",
            "unit_price",
            "delivery_fee",
            "total_cost",
            "ordered",
            "paid",
            "left",
            "purchases",
            "sponsor",
            "supplier",
            "supplier_ref",
            "supplier_ref_name",
            "priority",
            "status",
            "status_label",
            "status_raw",
            "is_secured",
            "photo",
            "has_local_photo",
            "photo_url",
            "photo_path",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "block_name",
            "project_code",
            "project_name",
            "supplier_ref_name",
            "sub_block_label",
            "source_row",
            "total_cost",
            "status_label",
            "is_secured",
            "photo",
            "has_local_photo",
            "photo_path",
            "created_at",
            "updated_at",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # A block code is unique in a season only: `block` is looked for in the season of the request.
        season = self.context.get("season")
        if season is not None and "block" in self.fields:
            self.fields["block"].queryset = BudgetBlock.objects.filter(season=season).select_related("season", "project")

    def _figures(self, obj: BudgetItem) -> dict:
        if getattr(obj, "_plan_figures", None) is None:
            obj._plan_figures = figures(obj)
        return obj._plan_figures

    @extend_schema_field(serializers.DecimalField(**MONEY))
    def get_ordered(self, obj: BudgetItem) -> str:
        return f"{self._figures(obj)['ordered']:.2f}"

    @extend_schema_field(serializers.DecimalField(**MONEY))
    def get_paid(self, obj: BudgetItem) -> str:
        return f"{self._figures(obj)['paid']:.2f}"

    @extend_schema_field(serializers.DecimalField(**MONEY))
    def get_left(self, obj: BudgetItem) -> str:
        return f"{self._figures(obj)['left']:.2f}"

    @extend_schema_field(BudgetItemPurchaseSerializer(many=True))
    def get_purchases(self, obj: BudgetItem):
        return BudgetItemPurchaseSerializer(self._figures(obj)["purchases"], many=True).data

    @extend_schema_field(BudgetItemSponsorSerializer(allow_null=True))
    def get_sponsor(self, obj: BudgetItem):
        request = self.context.get("request")
        if obj.sponsorship_id is None or request is None or not finance_access_for(request).can_manage_sponsors():
            return None
        return {"id": obj.sponsorship_id, "name": obj.sponsorship.sponsor_name}

    def get_sub_block_label(self, obj: BudgetItem) -> str:
        return str(obj.get_sub_block_display()) if obj.sub_block else ""

    def get_photo(self, obj: BudgetItem) -> str | None:
        return BudgetPhotoService.resolve_photo_url(obj, request=self.context.get("request"))

    def get_has_local_photo(self, obj: BudgetItem) -> bool:
        return bool(obj.photo_path)

    def validate_category(self, value: str) -> str:
        cleaned = (value or "").strip()
        if not cleaned:
            raise serializers.ValidationError("category cannot be empty.")
        return cleaned

    def validate_name(self, value: str) -> str:
        cleaned = (value or "").strip()
        if not cleaned:
            raise serializers.ValidationError("name cannot be empty.")
        return cleaned

    def validate_description(self, value: str) -> str:
        return (value or "").strip()

    def validate_supplier(self, value: str) -> str:
        return (value or "").strip()

    def validate_quantity(self, value: Decimal) -> Decimal:
        if value <= Decimal("0"):
            raise serializers.ValidationError("quantity must be greater than 0.")
        return value

    def validate_unit_price(self, value: Decimal) -> Decimal:
        if value < Decimal("0"):
            raise serializers.ValidationError("unit_price must be >= 0.")
        return value

    def validate_delivery_fee(self, value: Decimal) -> Decimal:
        if value < Decimal("0"):
            raise serializers.ValidationError("delivery_fee must be >= 0.")
        return value

    def validate_priority(self, value: str) -> str:
        val = (value or "").strip().upper()
        if val not in BudgetPriority.values:
            raise serializers.ValidationError(
                f"Invalid priority '{value}'. Must be one of: {', '.join(BudgetPriority.values)}."
            )
        return val

    def validate_photo_url(self, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        parsed = urlparse(cleaned)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise serializers.ValidationError("photo_url must be a valid http:// or https:// URL.")
        host = parsed.hostname.lower().rstrip(".")
        # SEC-M10: Reject localhost, internal hostnames, and private/loopback/link-local/reserved IPs.
        if host in ("localhost", "ip6-localhost") or host.endswith((".local", ".internal", ".localhost")):
            raise serializers.ValidationError("photo_url cannot point to a local or internal address.")
        try:
            ip = ipaddress.ip_address(host)
        except ValueError:
            ip = None
        if ip is not None and (
            ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast
        ):
            raise serializers.ValidationError("photo_url cannot point to a private or loopback IP address.")
        return cleaned

    def validate(self, attrs):
        if "status" in attrs:
            raw_input = attrs["status"]
            norm_status, raw_clean = normalize_sponsorship_status(raw_input)
            attrs["status"] = norm_status
            if "status_raw" not in attrs:
                attrs["status_raw"] = raw_clean or STATUS_LABELS.get(norm_status, "")
        elif "status_raw" in attrs and self.instance is None:
            norm_status, raw_clean = normalize_sponsorship_status(attrs["status_raw"])
            attrs["status"] = norm_status
            attrs["status_raw"] = raw_clean
        elif self.instance is None and "status" not in attrs:
            attrs["status"] = BudgetSponsorshipStatus.UNSECURED
            attrs.setdefault("status_raw", STATUS_LABELS.get(BudgetSponsorshipStatus.UNSECURED, ""))

        block = attrs.get("block") or (self.instance.block if self.instance else None)
        sub_block = attrs.get(
            "sub_block", self.instance.sub_block if self.instance else BudgetSubBlock.NONE
        )
        category = attrs.get("category", self.instance.category if self.instance else "")

        if block and block.code == BudgetBlockCode.MATE_ROV and not sub_block:
            up = category.upper()
            if up.startswith("FLOTTEUR"):
                attrs["sub_block"] = BudgetSubBlock.FLOTTEUR
            elif up.startswith("EXCELLENCE"):
                attrs["sub_block"] = BudgetSubBlock.EXCELLENCE
            else:
                attrs["sub_block"] = BudgetSubBlock.ROV

        if attrs.get("supplier_ref") is not None and not attrs.get("supplier"):
            if self.instance is None or not self.instance.supplier:
                attrs["supplier"] = attrs["supplier_ref"].name

        return attrs

    def create(self, validated_data):
        block = validated_data["block"]
        if validated_data.get("project") is None and block.project_id is not None:
            validated_data["project"] = block.project
        if "position" not in validated_data or validated_data["position"] is None:
            max_pos = (
                BudgetItem.objects.filter(block=block).aggregate(m=Max("position"))["m"] or 0
            )
            validated_data["position"] = max_pos + 1
        return super().create(validated_data)


# ------------------------------------------------------------------
# Structured OpenAPI Response Serializers (Zero OpenApiTypes.OBJECT)
# ------------------------------------------------------------------


class BudgetContingencyLineSerializer(serializers.Serializer):
    is_computed = serializers.BooleanField()
    block = serializers.CharField()
    category = serializers.CharField()
    name = serializers.CharField()
    description = serializers.CharField(allow_blank=True)
    quantity = serializers.CharField()
    unit_price = serializers.CharField()
    delivery_fee = serializers.CharField()
    total_cost = serializers.CharField()
    supplier = serializers.CharField()
    priority = serializers.ChoiceField(choices=BudgetPriority.choices)
    status = serializers.ChoiceField(choices=BudgetSponsorshipStatus.choices)
    status_label = serializers.CharField()
    rate = serializers.CharField()
    rate_percentage = serializers.CharField()


class BudgetSubBlockTotalSerializer(serializers.Serializer):
    code = serializers.CharField()
    label = serializers.CharField()
    item_count = serializers.IntegerField()
    total = serializers.CharField()


class BudgetBlockSummarySerializer(serializers.Serializer):
    code = serializers.CharField()
    name = serializers.CharField()
    subtitle = serializers.CharField(allow_blank=True)
    project_id = serializers.IntegerField(allow_null=True)
    project_code = serializers.CharField(allow_null=True)
    position = serializers.IntegerField()
    item_count = serializers.IntegerField()
    items_total = serializers.CharField()
    contingency_rate = serializers.CharField()
    contingency_amount = serializers.CharField()
    contingency_line = BudgetContingencyLineSerializer(allow_null=True)
    total = serializers.CharField()
    secured_amount = serializers.CharField()
    remaining_amount = serializers.CharField()
    ordered_amount = serializers.CharField()
    paid_amount = serializers.CharField()
    left_amount = serializers.CharField(help_text="Total - ordered - paid (remaining_amount is what is still to fund).")
    secured_ratio = serializers.CharField()
    secured_percentage = serializers.CharField()
    sub_blocks = BudgetSubBlockTotalSerializer(many=True)
    notes = serializers.CharField(allow_blank=True)


class BudgetStatusBreakdownSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=BudgetSponsorshipStatus.choices)
    label = serializers.CharField()
    is_secured = serializers.BooleanField()
    count = serializers.IntegerField()
    total = serializers.CharField()


class BudgetPriorityBreakdownSerializer(serializers.Serializer):
    priority = serializers.ChoiceField(choices=BudgetPriority.choices)
    count = serializers.IntegerField()
    total = serializers.CharField()


class BudgetProjectBreakdownSerializer(serializers.Serializer):
    project_id = serializers.IntegerField(allow_null=True)
    project_code = serializers.CharField()
    project_name = serializers.CharField()
    item_count = serializers.IntegerField()
    items_total = serializers.CharField()
    secured_amount = serializers.CharField()


class BudgetPlanSeasonSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    label = serializers.CharField()
    is_current = serializers.BooleanField()
    is_past = serializers.BooleanField(help_text="A season before the current one: its plan is read-only.")


class BudgetPlanSeasonRowSerializer(BudgetPlanSeasonSerializer):
    item_count = serializers.IntegerField(help_text="Lines of the plan, among the blocks the viewer sees.")


class BudgetPlanStartableSerializer(serializers.Serializer):
    """A season whose plan can be started. `id` is null for the next season, created with its plan."""

    id = serializers.IntegerField(allow_null=True)
    label = serializers.CharField()
    fs_project = serializers.IntegerField(allow_null=True, help_text="Project suggested for the Formula Student block.")
    rov_project = serializers.IntegerField(allow_null=True, help_text="Project suggested for the MATE ROV block.")


class BudgetPlanSeasonListSerializer(serializers.Serializer):
    results = BudgetPlanSeasonRowSerializer(many=True)
    can_start = serializers.BooleanField(help_text="The viewer starts the plans of the seasons (club admins).")
    to_start = BudgetPlanStartableSerializer(many=True)


class BudgetPlanStartSerializer(serializers.Serializer):
    season = serializers.PrimaryKeyRelatedField(
        queryset=Season.objects.all(), allow_null=True, help_text="Null: the season after the current one."
    )
    copy_from = serializers.PrimaryKeyRelatedField(
        queryset=Season.objects.all(), allow_null=True, required=False, help_text="Null: an empty plan."
    )
    fs_project = serializers.PrimaryKeyRelatedField(queryset=Project.objects.all(), allow_null=True, required=False)
    rov_project = serializers.PrimaryKeyRelatedField(queryset=Project.objects.all(), allow_null=True, required=False)

    def validate(self, attrs):
        season, source = attrs["season"], attrs.get("copy_from")
        if season is None and next_season_year() is None:
            raise serializers.ValidationError({"season": "The next season already exists: choose it."})
        if season is not None and is_past(season):
            raise serializers.ValidationError({"season": "The plan of a past season cannot be started."})
        if source is not None and source == season:
            raise serializers.ValidationError({"copy_from": "Choose another season to copy."})
        if source is not None and not BudgetItem.objects.filter(block__season=source).exists():
            raise serializers.ValidationError({"copy_from": "The plan of this season has no line to copy."})
        return attrs


class BudgetPlanSummarySerializer(serializers.Serializer):
    season = BudgetPlanSeasonSerializer(allow_null=True)
    currency = serializers.CharField()
    can_edit = serializers.BooleanField(required=False)
    item_count = serializers.IntegerField()
    fs_total = serializers.CharField()
    rov_items_total = serializers.CharField()
    rov_contingency_rate = serializers.CharField()
    rov_contingency_amount = serializers.CharField()
    rov_total = serializers.CharField()
    rov_sub_totals = serializers.DictField(child=serializers.CharField())
    grand_total = serializers.CharField()
    secured_amount = serializers.CharField()
    remaining_amount = serializers.CharField()
    ordered_amount = serializers.CharField()
    paid_amount = serializers.CharField()
    left_amount = serializers.CharField(help_text="Total - ordered - paid (remaining_amount is what is still to fund).")
    over_count = serializers.IntegerField(help_text="Lines that cost more than planned.")
    secured_ratio = serializers.CharField()
    secured_percentage = serializers.CharField()
    blocks = BudgetBlockSummarySerializer(many=True)
    blocks_by_code = serializers.DictField(child=BudgetBlockSummarySerializer())
    by_status = BudgetStatusBreakdownSerializer(many=True)
    by_priority = BudgetPriorityBreakdownSerializer(many=True)
    by_project = BudgetProjectBreakdownSerializer(many=True)


class BudgetPlanBlockListResponseSerializer(serializers.Serializer):
    results = BudgetBlockSerializer(many=True)
    summary = BudgetPlanSummarySerializer()


class BudgetPlanBlockDetailResponseSerializer(BudgetBlockSerializer):
    summary = BudgetPlanSummarySerializer(read_only=True)

    class Meta(BudgetBlockSerializer.Meta):
        fields = BudgetBlockSerializer.Meta.fields + ["summary"]


class BudgetPlanItemListResponseSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    next = serializers.CharField(allow_null=True)
    previous = serializers.CharField(allow_null=True)
    results = BudgetItemSerializer(many=True)
    summary = BudgetPlanSummarySerializer()


class BudgetPlanItemWithSummarySerializer(BudgetItemSerializer):
    summary = BudgetPlanSummarySerializer(read_only=True)

    class Meta(BudgetItemSerializer.Meta):
        fields = BudgetItemSerializer.Meta.fields + ["summary"]


class BudgetPlanItemDeleteResponseSerializer(serializers.Serializer):
    deleted_id = serializers.IntegerField()
    summary = BudgetPlanSummarySerializer()


class BudgetPlanPhotoUploadRequestSerializer(serializers.Serializer):
    file = serializers.ImageField()


class BudgetPlanPhotoResponseSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    photo = serializers.CharField(allow_null=True)
    url = serializers.CharField(allow_null=True, required=False)
    photo_path = serializers.CharField(allow_null=True)
    photo_url = serializers.CharField(allow_null=True)


# --- The purchases on the lines of the plan ---


class PlanLineChoiceSerializer(serializers.Serializer):
    """A line a purchase may be put on."""

    id = serializers.IntegerField()
    name = serializers.CharField()
    category = serializers.CharField()
    block_name = serializers.CharField(source="block.name")
    season = serializers.CharField(source="block.season.label")


class PurchasePlanLineSerializer(serializers.Serializer):
    """The line of the plan a purchase is on, with the figures of that line."""

    id = serializers.IntegerField()
    name = serializers.CharField()
    category = serializers.CharField()
    block_name = serializers.CharField()
    season = serializers.CharField()
    season_id = serializers.IntegerField()
    planned = serializers.DecimalField(**MONEY)
    ordered = serializers.DecimalField(**MONEY)
    paid = serializers.DecimalField(**MONEY)
    left = serializers.DecimalField(**MONEY)


class PurchasePlanSerializer(serializers.Serializer):
    line = PurchasePlanLineSerializer(allow_null=True, help_text="Null when it is on none, or on one the viewer does not see.")
    is_elsewhere = serializers.BooleanField(help_text="On a line the viewer does not see.")
    can_change = serializers.BooleanField()
    options = PlanLineChoiceSerializer(many=True, help_text="The lines it may be put on; empty when it cannot change.")


class PurchasePlanWriteSerializer(serializers.Serializer):
    line = serializers.PrimaryKeyRelatedField(queryset=BudgetItem.objects.all(), allow_null=True, help_text="Null: on no line.")


class PurchaseWithoutLineSerializer(BudgetItemPurchaseSerializer):
    ordered_at = serializers.DateField(allow_null=True)


class PurchasesWithoutLineSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    amount = serializers.DecimalField(help_text="Ordered and paid, in dinars, on no line of the plan.", **MONEY)
    can_change = serializers.BooleanField()
    results = PurchaseWithoutLineSerializer(many=True, help_text="The newest ones only.")
    options = PlanLineChoiceSerializer(many=True)
