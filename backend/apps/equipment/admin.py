from django.contrib import admin

from . import workflow
from .models import (
    Equipment, EquipmentCertification, EquipmentEvent, EquipmentLoan, EquipmentMaintenance, EquipmentReservation,
    EquipmentStatus,
)


class NeverDeleted(admin.ModelAdmin):
    """The equipment is retired in the ERP, never deleted: its loans and its history would go with it."""

    def has_delete_permission(self, request, obj=None):
        return False


class ReadOnly(NeverDeleted):
    """Recorded in the ERP only, which writes each change in the item's history."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Equipment)
class EquipmentAdmin(NeverDeleted):
    list_display = ("code", "name", "category", "status", "location", "requires_certification", "loanable")
    list_display_links = ("code", "name")
    list_filter = ("status", "category", "requires_certification", "loanable")
    search_fields = ("name", "location", "reference", "serial_number")
    # Changed in the ERP: a loan, a return, a maintenance or a retirement comes with it.
    readonly_fields = ("scan_id", "status", "last_maintenance_at")

    def has_change_permission(self, request, obj=None):
        retired = obj is not None and obj.status == EquipmentStatus.RETIRED
        return not retired and super().has_change_permission(request, obj)

    def save_model(self, request, obj, form, change):
        """Through the workflow, so that the history says it."""
        values = {name: form.cleaned_data[name] for name in form.changed_data}
        if change:
            workflow.edit(Equipment.objects.select_for_update().get(pk=obj.pk), values, request.user)
        else:
            super().save_model(request, obj, form, change)
            workflow.record(obj, "created", request.user)


@admin.register(EquipmentEvent)
class EquipmentEventAdmin(ReadOnly):
    list_display = ("at", "equipment", "kind", "actor", "member")
    list_filter = ("kind",)
    search_fields = ("equipment__name",)
    list_select_related = ("equipment", "actor", "member")


@admin.register(EquipmentCertification)
class EquipmentCertificationAdmin(admin.ModelAdmin):
    list_display = ("equipment", "member", "granted_by", "granted_at", "revoked_at")
    list_filter = ("equipment",)
    autocomplete_fields = ("equipment",)


@admin.register(EquipmentReservation)
class EquipmentReservationAdmin(admin.ModelAdmin):
    list_display = ("equipment", "reserved_by", "reserved_from", "reserved_to", "status")
    list_filter = ("status",)


@admin.register(EquipmentLoan)
class EquipmentLoanAdmin(ReadOnly):
    list_display = ("equipment", "borrower", "status", "due_date", "requested_at")
    list_filter = ("status",)


@admin.register(EquipmentMaintenance)
class EquipmentMaintenanceAdmin(ReadOnly):
    list_display = ("equipment", "performed_by", "performed_at", "cost")
