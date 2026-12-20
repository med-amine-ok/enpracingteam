from django.contrib import admin

from .models import (
    BomApprovalLog,
    BomAssembly,
    BomCostItem,
    BomDocument,
    BomLine,
    BomRateCatalogItem,
    BomSection,
    BomTemplate,
)


@admin.register(BomTemplate)
class BomTemplateAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "export_renderer",
        "default_currency",
        "enable_make_buy",
        "enable_pmft_breakdown",
        "enable_carbon_footprint",
        "is_active",
    )
    list_filter = ("export_renderer", "is_active", "is_system_seeded")
    search_fields = ("code", "name")


@admin.register(BomRateCatalogItem)
class BomRateCatalogItemAdmin(admin.ModelAdmin):
    list_display = (
        "item_type",
        "name",
        "project",
        "default_unit",
        "default_unit_cost",
        "currency",
        "default_unit_carbon_kg",
        "is_active",
    )
    list_filter = ("item_type", "currency", "is_active", "project")
    search_fields = ("code", "name")


@admin.register(BomDocument)
class BomDocumentAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "code",
        "revision_number",
        "project",
        "template",
        "status",
        "currency",
        "total_cost",
        "total_carbon_kg",
        "updated_at",
    )
    list_filter = ("status", "currency", "template", "project")
    search_fields = ("title", "code")
    readonly_fields = ("total_cost", "total_carbon_kg", "created_at", "updated_at")


@admin.register(BomSection)
class BomSectionAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "bom", "sort_order", "color_hex", "total_cost", "total_carbon_kg")
    list_filter = ("bom",)
    search_fields = ("code", "name")


@admin.register(BomAssembly)
class BomAssemblyAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "section", "owner_org_unit", "subsystem", "total_cost", "total_carbon_kg")
    list_filter = ("section__bom", "owner_org_unit")
    search_fields = ("code", "name")


@admin.register(BomLine)
class BomLineAdmin(admin.ModelAdmin):
    list_display = (
        "line_code",
        "name",
        "assembly",
        "make_or_buy",
        "quantity",
        "unit",
        "unit_cost",
        "extended_cost",
        "needs_review",
    )
    list_filter = ("make_or_buy", "needs_review", "assembly__section__bom")
    search_fields = ("line_code", "name", "comments")


@admin.register(BomCostItem)
class BomCostItemAdmin(admin.ModelAdmin):
    list_display = (
        "item_code",
        "item_type",
        "name",
        "bom_line",
        "quantity",
        "unit",
        "unit_cost",
        "extended_cost",
        "needs_review",
    )
    list_filter = ("item_type", "needs_review")
    search_fields = ("item_code", "name", "comments")


@admin.register(BomApprovalLog)
class BomApprovalLogAdmin(admin.ModelAdmin):
    list_display = ("bom", "from_status", "to_status", "actor", "created_at")
    list_filter = ("to_status",)
    readonly_fields = ("bom", "from_status", "to_status", "actor", "comment", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
