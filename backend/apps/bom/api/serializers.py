"""
DRF serializers for apps.bom.
All serializers strictly expose operational BOM fields and never touch ranking data.
"""
from __future__ import annotations

from decimal import Decimal

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.bom.models import (
    BomApprovalLog,
    BomAssembly,
    BomCostItem,
    BomCurrency,
    BomDocument,
    BomLine,
    BomRateCatalogItem,
    BomSection,
    BomStatus,
    BomTemplate,
    BomUnit,
    CostItemType,
    MakeOrBuy,
)
from apps.bom.permissions import (
    is_bom_dept_editor_or_manager,
    is_bom_manager,
)
from apps.purchasing.models import PurchasePriority


class BomTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = BomTemplate
        fields = [
            "id",
            "code",
            "name",
            "description",
            "export_renderer",
            "default_currency",
            "enable_make_buy",
            "enable_pmft_breakdown",
            "enable_carbon_footprint",
            "enable_cover_page",
            "default_sections_json",
            "is_system_seeded",
            "is_active",
        ]
        read_only_fields = fields


class BomRateCatalogItemSerializer(serializers.ModelSerializer):
    item_type_display = serializers.CharField(source="get_item_type_display", read_only=True)
    can_edit = serializers.SerializerMethodField()
    can_delete = serializers.SerializerMethodField()

    class Meta:
        model = BomRateCatalogItem
        fields = [
            "id",
            "code",
            "project",
            "item_type",
            "item_type_display",
            "name",
            "default_unit",
            "default_unit_cost",
            "currency",
            "default_unit_carbon_kg",
            "default_cost_comment",
            "default_carbon_comment",
            "is_active",
            "can_edit",
            "can_delete",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "item_type_display", "can_edit", "can_delete", "created_at", "updated_at"]

    def _can_manage(self, obj: BomRateCatalogItem) -> bool:
        from apps.bom.permissions import can_manage_rate_catalog

        request = self.context.get("request")
        if not request or not getattr(request, "user", None):
            return False
        return can_manage_rate_catalog(request.user, obj.project)

    def get_can_edit(self, obj: BomRateCatalogItem) -> bool:
        return self._can_manage(obj)

    def get_can_delete(self, obj: BomRateCatalogItem) -> bool:
        return self._can_manage(obj)


class BomApprovalLogSerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = BomApprovalLog
        fields = ["id", "from_status", "to_status", "actor", "actor_name", "comment", "created_at"]
        read_only_fields = fields

    def get_actor_name(self, obj: BomApprovalLog) -> str:
        return str(obj.actor) if obj.actor_id else ""


class BomCostItemSerializer(serializers.ModelSerializer):
    item_type_display = serializers.CharField(source="get_item_type_display", read_only=True)
    stock_available_qty = serializers.SerializerMethodField()

    class Meta:
        model = BomCostItem
        fields = [
            "id",
            "bom_line",
            "item_code",
            "sequence_number",
            "item_type",
            "item_type_display",
            "name",
            "comments",
            "quantity",
            "unit",
            "unit_cost",
            "cost_comments",
            "unit_carbon_kg",
            "carbon_comments",
            "extended_cost",
            "extended_carbon_kg",
            "rate_catalog_item",
            "catalog_part",
            "stock_available_qty",
            "needs_review",
            "review_note",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "bom_line",
            "item_type_display",
            "extended_cost",
            "extended_carbon_kg",
            "stock_available_qty",
            "created_at",
            "updated_at",
        ]

    @extend_schema_field(serializers.IntegerField(allow_null=True))
    def get_stock_available_qty(self, obj: BomCostItem) -> int | None:
        stock_map = self.context.get("stock_map")
        if stock_map is None or obj.catalog_part_id is None:
            return None
        return stock_map.get(obj.catalog_part_id, 0)


class BomCostItemWriteSerializer(serializers.Serializer):
    item_code = serializers.CharField(max_length=60, required=False, allow_blank=True)
    sequence_number = serializers.IntegerField(min_value=1, required=False)
    item_type = serializers.ChoiceField(choices=CostItemType.choices, required=False)
    name = serializers.CharField(max_length=200, required=False)
    comments = serializers.CharField(required=False, allow_blank=True, default="")
    quantity = serializers.DecimalField(
        max_digits=12, decimal_places=4, min_value=Decimal("0.0001"), required=False
    )
    unit = serializers.ChoiceField(choices=BomUnit.choices, required=False)
    unit_cost = serializers.DecimalField(
        max_digits=16, decimal_places=6, min_value=Decimal("0"), required=False, allow_null=True
    )
    cost_comments = serializers.CharField(max_length=255, required=False, allow_blank=True)
    unit_carbon_kg = serializers.DecimalField(
        max_digits=12, decimal_places=6, min_value=Decimal("0"), required=False, allow_null=True
    )
    carbon_comments = serializers.CharField(max_length=255, required=False, allow_blank=True)
    rate_catalog_item_id = serializers.IntegerField(required=False, allow_null=True)
    catalog_part_id = serializers.IntegerField(required=False, allow_null=True)
    needs_review = serializers.BooleanField(required=False)
    review_note = serializers.CharField(max_length=255, required=False, allow_blank=True)


class BomLineSerializer(serializers.ModelSerializer):
    make_or_buy_display = serializers.CharField(source="get_make_or_buy_display", read_only=True)
    owner_org_unit_name = serializers.SerializerMethodField()
    subsystem_name = serializers.SerializerMethodField()
    catalog_part_name = serializers.SerializerMethodField()
    stock_available_qty = serializers.SerializerMethodField()
    shortage_qty = serializers.SerializerMethodField()
    cost_items = BomCostItemSerializer(many=True, read_only=True)

    class Meta:
        model = BomLine
        fields = [
            "id",
            "assembly",
            "line_code",
            "sequence_number",
            "name",
            "make_or_buy",
            "make_or_buy_display",
            "comments",
            "quantity",
            "unit",
            "unit_cost",
            "cost_comments",
            "unit_carbon_kg",
            "carbon_comments",
            "extended_cost",
            "extended_carbon_kg",
            "catalog_part",
            "catalog_part_name",
            "stock_available_qty",
            "shortage_qty",
            "owner_org_unit",
            "owner_org_unit_name",
            "subsystem",
            "subsystem_name",
            "needs_review",
            "review_note",
            "cost_items",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_owner_org_unit_name(self, obj: BomLine) -> str | None:
        return obj.owner_org_unit.name if obj.owner_org_unit_id else None

    def get_subsystem_name(self, obj: BomLine) -> str | None:
        return obj.subsystem.name if obj.subsystem_id else None

    def get_catalog_part_name(self, obj: BomLine) -> str | None:
        return obj.catalog_part.name if obj.catalog_part_id else None

    @extend_schema_field(serializers.IntegerField(allow_null=True))
    def get_stock_available_qty(self, obj: BomLine) -> int | None:
        stock_map = self.context.get("stock_map")
        if stock_map is None or obj.catalog_part_id is None:
            return None
        return stock_map.get(obj.catalog_part_id, 0)

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_shortage_qty(self, obj: BomLine) -> str | None:
        avail = self.get_stock_available_qty(obj)
        if avail is None:
            return None
        diff = obj.quantity - Decimal(avail)
        return str(max(Decimal("0"), diff))


class BomLineWriteSerializer(serializers.Serializer):
    line_code = serializers.CharField(max_length=50, required=False, allow_blank=True)
    sequence_number = serializers.IntegerField(min_value=1, required=False)
    name = serializers.CharField(max_length=255, required=False)
    make_or_buy = serializers.ChoiceField(choices=MakeOrBuy.choices, required=False)
    comments = serializers.CharField(required=False, allow_blank=True)
    quantity = serializers.DecimalField(
        max_digits=12, decimal_places=4, min_value=Decimal("0.0001"), required=False
    )
    unit = serializers.ChoiceField(choices=BomUnit.choices, required=False)
    unit_cost = serializers.DecimalField(
        max_digits=16, decimal_places=6, min_value=Decimal("0"), required=False, allow_null=True
    )
    cost_comments = serializers.CharField(max_length=255, required=False, allow_blank=True)
    unit_carbon_kg = serializers.DecimalField(
        max_digits=12, decimal_places=6, min_value=Decimal("0"), required=False, allow_null=True
    )
    carbon_comments = serializers.CharField(max_length=255, required=False, allow_blank=True)
    catalog_part_id = serializers.IntegerField(required=False, allow_null=True)
    owner_org_unit_id = serializers.IntegerField(required=False, allow_null=True)
    subsystem_id = serializers.IntegerField(required=False, allow_null=True)
    needs_review = serializers.BooleanField(required=False)
    review_note = serializers.CharField(max_length=255, required=False, allow_blank=True)


class BomAssemblySerializer(serializers.ModelSerializer):
    owner_org_unit_name = serializers.SerializerMethodField()
    subsystem_name = serializers.SerializerMethodField()
    can_edit = serializers.SerializerMethodField()
    can_add_line = serializers.SerializerMethodField()
    lines = BomLineSerializer(many=True, read_only=True)

    class Meta:
        model = BomAssembly
        fields = [
            "id",
            "section",
            "code",
            "name",
            "sort_order",
            "owner_org_unit",
            "owner_org_unit_name",
            "subsystem",
            "subsystem_name",
            "can_edit",
            "can_add_line",
            "total_cost",
            "total_carbon_kg",
            "lines",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_owner_org_unit_name(self, obj: BomAssembly) -> str | None:
        return obj.owner_org_unit.name if obj.owner_org_unit_id else None

    def get_subsystem_name(self, obj: BomAssembly) -> str | None:
        return obj.subsystem.name if obj.subsystem_id else None

    def get_can_edit(self, obj: BomAssembly) -> bool:
        request = self.context.get("request")
        if not request or not getattr(request, "user", None):
            return False
        cache = self.context.get("_bom_perm_cache")
        if cache is not None:
            if not cache["is_draft"]:
                return False
            if cache["is_manager"]:
                return True
            return obj.owner_org_unit_id is not None and obj.owner_org_unit_id in cache["headed_participating"]
        from apps.bom.permissions import is_bom_dept_editor_or_manager

        bom = obj.section.bom
        if bom.status != BomStatus.DRAFT:
            return False
        return is_bom_dept_editor_or_manager(
            request.user, bom.project, target_org_unit_id=obj.owner_org_unit_id, allow_unassigned=False
        )

    def get_can_add_line(self, obj: BomAssembly) -> bool:
        request = self.context.get("request")
        if not request or not getattr(request, "user", None):
            return False
        cache = self.context.get("_bom_perm_cache")
        if cache is not None:
            if not cache["is_draft"]:
                return False
            if cache["is_manager"]:
                return True
            if obj.owner_org_unit_id is not None and obj.owner_org_unit_id in cache["headed_participating"]:
                return True
            return obj.subsystem_id is not None and obj.subsystem_id in cache["assigned_subsystems"]
        from apps.bom.permissions import is_bom_contributor_or_manager

        bom = obj.section.bom
        if bom.status != BomStatus.DRAFT:
            return False
        return is_bom_contributor_or_manager(
            request.user,
            bom.project,
            target_org_unit_id=obj.owner_org_unit_id,
            target_subsystem_id=obj.subsystem_id,
        )


class BomAssemblyWriteSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=20, required=False, allow_blank=True)
    name = serializers.CharField(max_length=200, required=False)
    sort_order = serializers.IntegerField(min_value=1, required=False)
    owner_org_unit_id = serializers.IntegerField(required=False, allow_null=True)
    subsystem_id = serializers.IntegerField(required=False, allow_null=True)


class BomSectionSerializer(serializers.ModelSerializer):
    assemblies = BomAssemblySerializer(many=True, read_only=True)

    class Meta:
        model = BomSection
        fields = [
            "id",
            "bom",
            "code",
            "name",
            "color_hex",
            "sort_order",
            "total_cost",
            "total_carbon_kg",
            "assemblies",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class BomSectionWriteSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=20, required=False)
    name = serializers.CharField(max_length=150, required=False)
    color_hex = serializers.CharField(max_length=7, required=False)
    sort_order = serializers.IntegerField(min_value=1, required=False)


class BomPermissionsSerializer(serializers.Serializer):
    can_manage = serializers.BooleanField()
    can_approve = serializers.BooleanField()
    can_edit_dept = serializers.BooleanField()
    can_contribute = serializers.BooleanField()
    can_submit = serializers.BooleanField()
    can_create_revision = serializers.BooleanField()
    can_manage_procurement = serializers.BooleanField()


class BomDocumentListSerializer(serializers.ModelSerializer):
    project_code = serializers.CharField(source="project.code", read_only=True)
    project_name = serializers.CharField(source="project.name", read_only=True)
    template_code = serializers.CharField(source="template.code", read_only=True)
    template_name = serializers.CharField(source="template.name", read_only=True)
    revision_label = serializers.CharField(read_only=True)
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = BomDocument
        fields = [
            "id",
            "project",
            "project_code",
            "project_name",
            "template",
            "template_code",
            "template_name",
            "code",
            "title",
            "revision_number",
            "revision_label",
            "previous_revision",
            "status",
            "currency",
            "metadata",
            "total_cost",
            "total_carbon_kg",
            "created_by",
            "created_by_name",
            "submitted_at",
            "approved_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_created_by_name(self, obj: BomDocument) -> str:
        return str(obj.created_by) if obj.created_by_id else ""


class BomDocumentDetailSerializer(BomDocumentListSerializer):
    template_detail = BomTemplateSerializer(source="template", read_only=True)
    cover_image = serializers.SerializerMethodField()
    competition_logo = serializers.SerializerMethodField()
    sections = BomSectionSerializer(many=True, read_only=True)
    approval_logs = BomApprovalLogSerializer(many=True, read_only=True)
    submitted_by_name = serializers.SerializerMethodField()
    approved_by_name = serializers.SerializerMethodField()
    permissions = serializers.SerializerMethodField()

    class Meta(BomDocumentListSerializer.Meta):
        fields = BomDocumentListSerializer.Meta.fields + [
            "template_detail",
            "cover_image",
            "competition_logo",
            "submitted_by",
            "submitted_by_name",
            "approved_by",
            "approved_by_name",
            "permissions",
            "sections",
            "approval_logs",
        ]
        read_only_fields = fields

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_cover_image(self, obj: BomDocument) -> str | None:
        if obj.cover_image and obj.cover_image.name:
            return f"/api/bom/{obj.pk}/cover-image/"
        return None

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_competition_logo(self, obj: BomDocument) -> str | None:
        if obj.competition_logo and obj.competition_logo.name:
            return f"/api/bom/{obj.pk}/competition-logo/"
        return None

    def get_submitted_by_name(self, obj: BomDocument) -> str | None:
        return str(obj.submitted_by) if obj.submitted_by_id else None

    def get_approved_by_name(self, obj: BomDocument) -> str | None:
        return str(obj.approved_by) if obj.approved_by_id else None

    def to_representation(self, instance: BomDocument):
        self._prime_perm_cache(instance)
        return super().to_representation(instance)

    def _prime_perm_cache(self, obj: BomDocument) -> dict:
        existing = self.context.get("_bom_perm_cache")
        if existing is not None and existing.get("bom_id") == obj.pk:
            return existing
        request = self.context.get("request")
        user = getattr(request, "user", None)
        is_draft = obj.status == BomStatus.DRAFT
        if not user or not getattr(user, "is_authenticated", False):
            cache = {
                "bom_id": obj.pk,
                "is_draft": is_draft,
                "is_manager": False,
                "headed_participating": set(),
                "assigned_subsystems": set(),
            }
            self.context["_bom_perm_cache"] = cache
            return cache

        project = obj.project
        mgr = False
        if user.is_superuser or project.project_manager_id == user.pk or (
            project.parent_project_id and project.parent_project.project_manager_id == user.pk
        ):
            mgr = True
        else:
            from apps.members.access import ADMIN_ROLES, BOARD_UNIT, BUREAU_MEMBER_ROLE
            from apps.members.models import MemberRoleType, Membership, OrgUnitType

            active_rows = list(
                Membership.objects.filter(member_id=user.pk, end_date__isnull=True).values_list(
                    "org_unit_id",
                    "org_unit__code",
                    "org_unit__type",
                    "org_unit__parent_id",
                    "org_unit__parent__type",
                    "role__role_type",
                    "role__code",
                )
            )
            for ou_id, ou_code, ou_type, ou_parent_id, ou_parent_type, r_type, r_code in active_rows:
                if (ou_code == BOARD_UNIT and r_type == MemberRoleType.ADMIN) or r_code in ADMIN_ROLES:
                    mgr = True
                    break
                is_direct_team = ou_id == project.org_unit_id and ou_type == OrgUnitType.TECHNICAL_TEAM
                is_team_board = (
                    ou_type in (OrgUnitType.GOVERNING_BODY, OrgUnitType.TECHNICAL_DEPARTMENT)
                    and ou_parent_id == project.org_unit_id
                    and ou_parent_type == OrgUnitType.TECHNICAL_TEAM
                )
                if (
                    (is_direct_team or is_team_board)
                    and r_type == MemberRoleType.ADMIN
                    and r_code != BUREAU_MEMBER_ROLE
                ):
                    mgr = True
                    break
            if not mgr:
                mgr = is_bom_manager(user, project)

        headed_participating: set[int] = set()
        assigned_subsystems: set[int] = set()
        if not mgr:
            from apps.bom.permissions import _headed_org_unit_ids, _project_participating_org_ids
            from apps.subsystems.models import MemberSubsystem

            user_headed = _headed_org_unit_ids(user)
            if user_headed:
                headed_participating = user_headed & _project_participating_org_ids(project)
            assigned_subsystems = set(
                MemberSubsystem.objects.filter(
                    member_id=user.pk, end_date__isnull=True, subsystem__project_id=project.id
                ).values_list("subsystem_id", flat=True)
            )

        cache = {
            "bom_id": obj.pk,
            "is_draft": is_draft,
            "is_manager": mgr,
            "headed_participating": headed_participating,
            "assigned_subsystems": assigned_subsystems,
        }
        self.context["_bom_perm_cache"] = cache
        return cache

    @extend_schema_field(BomPermissionsSerializer)
    def get_permissions(self, obj: BomDocument) -> dict[str, bool]:
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if not user or not getattr(user, "is_authenticated", False):
            return {
                "can_manage": False,
                "can_approve": False,
                "can_edit_dept": False,
                "can_contribute": False,
                "can_submit": False,
                "can_create_revision": False,
                "can_manage_procurement": False,
            }
        cache = self._prime_perm_cache(obj)
        mgr = cache["is_manager"]
        approver = mgr
        dept_ed = mgr or bool(cache["headed_participating"])
        has_sub_contrib = dept_ed or bool(cache["assigned_subsystems"])
        return {
            "can_manage": mgr,
            "can_approve": approver and (obj.submitted_by_id != user.pk or user.is_superuser),
            "can_edit_dept": dept_ed,
            "can_contribute": has_sub_contrib,
            "can_submit": mgr and obj.status == BomStatus.DRAFT,
            "can_create_revision": mgr and obj.status in (BomStatus.APPROVED, BomStatus.SUPERSEDED),
            "can_manage_procurement": mgr and obj.status == BomStatus.APPROVED,
        }


class BomDocumentCreateSerializer(serializers.Serializer):
    project_id = serializers.IntegerField()
    template_id = serializers.IntegerField(required=False)
    template_code = serializers.SlugField(required=False)
    title = serializers.CharField(max_length=255)
    code = serializers.SlugField(max_length=100, required=False, allow_blank=True)
    currency = serializers.ChoiceField(choices=BomCurrency.choices, required=False)
    metadata = serializers.JSONField(required=False)
    clone_from_bom_id = serializers.IntegerField(required=False, allow_null=True)
    populate_default_sections = serializers.BooleanField(required=False, default=True)


class BomDocumentUpdateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255, required=False)
    currency = serializers.ChoiceField(choices=BomCurrency.choices, required=False)
    metadata = serializers.JSONField(required=False)
    cover_image = serializers.FileField(required=False, allow_null=True)
    competition_logo = serializers.FileField(required=False, allow_null=True)


class BomWorkflowActionSerializer(serializers.Serializer):
    comment = serializers.CharField(required=False, allow_blank=True, default="")


class BomCompletenessResponseSerializer(serializers.Serializer):
    bom_id = serializers.IntegerField()
    revision_label = serializers.CharField()
    status = serializers.ChoiceField(choices=BomStatus.choices)
    total_lines = serializers.IntegerField()
    bought_lines = serializers.IntegerField()
    made_lines = serializers.IntegerField()
    priced_lines = serializers.IntegerField()
    unpriced_bought_line_ids = serializers.ListField(child=serializers.IntegerField())
    empty_made_line_ids = serializers.ListField(child=serializers.IntegerField())
    unpriced_made_line_ids = serializers.ListField(child=serializers.IntegerField())
    unpriced_cost_item_ids = serializers.ListField(child=serializers.IntegerField())
    flagged_review_line_ids = serializers.ListField(child=serializers.IntegerField())
    flagged_review_cost_item_ids = serializers.ListField(child=serializers.IntegerField())
    missing_metadata_fields = serializers.ListField(child=serializers.CharField())
    completion_pct = serializers.FloatField()
    is_ready_for_submission = serializers.BooleanField()
    total_cost = serializers.CharField()
    total_carbon_kg = serializers.CharField()


class BomProcurementItemSerializer(serializers.Serializer):
    source_type = serializers.ChoiceField(choices=[("line", "line"), ("cost_item", "cost_item")])
    source_id = serializers.IntegerField()
    code = serializers.CharField(allow_blank=True)
    section_code = serializers.CharField()
    assembly_name = serializers.CharField()
    parent_part_name = serializers.CharField(allow_null=True, required=False)
    name = serializers.CharField()
    classification = serializers.CharField()
    required_qty = serializers.CharField()
    unit = serializers.CharField()
    catalog_part_id = serializers.IntegerField(allow_null=True)
    estimated_unit_cost = serializers.CharField(allow_null=True)
    stock_available_qty = serializers.IntegerField()
    existing_open_pr_qty = serializers.IntegerField()
    recommended_order_qty = serializers.IntegerField()


class BomProcurementPreviewResponseSerializer(serializers.Serializer):
    bom_id = serializers.IntegerField()
    revision_label = serializers.CharField()
    currency = serializers.ChoiceField(choices=BomCurrency.choices)
    total_purchasable_items = serializers.IntegerField()
    items_with_shortage = serializers.IntegerField()
    items = BomProcurementItemSerializer(many=True)


class BomProcurementSelectionSerializer(serializers.Serializer):
    source_type = serializers.ChoiceField(choices=[("line", "line"), ("cost_item", "cost_item")])
    source_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True)


class BomGeneratePurchaseRequestsRequestSerializer(serializers.Serializer):
    selections = BomProcurementSelectionSerializer(many=True)
    priority = serializers.ChoiceField(choices=PurchasePriority.choices, required=False, allow_null=True)
    requested_date = serializers.DateField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class BomGeneratedPurchaseRequestSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    part_id = serializers.IntegerField()
    quantity = serializers.IntegerField()
    status = serializers.CharField()
    bom_line_id = serializers.IntegerField(allow_null=True)
    bom_cost_item_id = serializers.IntegerField(allow_null=True)


class BomGeneratePurchaseRequestsResponseSerializer(serializers.Serializer):
    created = BomGeneratedPurchaseRequestSerializer(many=True)
