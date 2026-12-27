from django.contrib import admin

from .models import Budget, BudgetBlock, BudgetItem, Expense, SponsorPack, Sponsorship


@admin.register(Budget)
class BudgetAdmin(admin.ModelAdmin):
    list_display = ("org_unit", "fiscal_year", "allocated_amount")


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ("budget", "amount", "category", "recorded_by", "recorded_at")
    list_filter = ("category",)
    readonly_fields = ("created_at",)


@admin.register(Sponsorship)
class SponsorshipAdmin(admin.ModelAdmin):
    list_display = ("sponsor_name", "pack", "amount", "estimated_value", "currency", "status", "managed_by")
    list_filter = ("status", "pack")
    search_fields = ("sponsor_name",)


@admin.register(SponsorPack)
class SponsorPackAdmin(admin.ModelAdmin):
    list_display = ("code", "minimum_value", "currency")


@admin.register(BudgetBlock)
class BudgetBlockAdmin(admin.ModelAdmin):
    list_display = ("season", "code", "name", "project", "position", "contingency_rate", "contingency_status")
    list_filter = ("season", "contingency_status")
    search_fields = ("code", "name", "subtitle")
    list_select_related = ("season", "project")


@admin.register(BudgetItem)
class BudgetItemAdmin(admin.ModelAdmin):
    list_display = (
        "position",
        "block",
        "project",
        "sub_block",
        "category",
        "name",
        "quantity",
        "unit_price",
        "delivery_fee",
        "total_cost",
        "priority",
        "status",
    )
    list_filter = ("block__season", "block", "project", "sub_block", "priority", "status")
    search_fields = ("name", "category", "supplier", "description")
    readonly_fields = ("total_cost", "created_at", "updated_at")
    list_select_related = ("block", "project", "supplier_ref")
