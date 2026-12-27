from django.contrib import admin

from apps.members.access import is_club_system_admin

from .models import (
    LifecycleStep,
    MemberSubsystem,
    Subsystem,
    SubsystemStatusHistory,
    SubsystemStepProgress,
)


class _ClubAdminOnlyMixin:
    """SEC-C07: Strictly restrict Django Admin access to Club System Administrators."""

    def has_module_permission(self, request):
        return is_club_system_admin(request.user)

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs if is_club_system_admin(request.user) else qs.none()

    def has_view_permission(self, request, obj=None):
        return is_club_system_admin(request.user) and super().has_view_permission(request, obj)

    def has_add_permission(self, request):
        return is_club_system_admin(request.user) and super().has_add_permission(request)

    def has_change_permission(self, request, obj=None):
        return is_club_system_admin(request.user) and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return is_club_system_admin(request.user) and super().has_delete_permission(request, obj)


@admin.register(Subsystem)
class SubsystemAdmin(_ClubAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("name", "code", "project", "org_unit", "parent_subsystem", "status")
    list_filter = ("project", "org_unit", "status")
    search_fields = ("name", "code", "description")
    list_select_related = ("project", "org_unit", "parent_subsystem")


@admin.register(SubsystemStatusHistory)
class SubsystemStatusHistoryAdmin(_ClubAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("subsystem", "from_status", "to_status", "source", "changed_by", "changed_at")
    list_filter = ("to_status", "source")
    search_fields = ("subsystem__name", "subsystem__code", "reason")
    list_select_related = ("subsystem", "changed_by")
    readonly_fields = ("subsystem", "from_status", "to_status", "source", "changed_by", "reason", "changed_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(LifecycleStep)
class LifecycleStepAdmin(_ClubAdminOnlyMixin, admin.ModelAdmin):
    list_display = (
        "step_order",
        "name",
        "project",
        "is_validation_step",
        "requires_validation",
        "is_system_seeded",
        "applies_to_ic",
        "applies_to_ev",
    )
    list_filter = ("project", "is_validation_step", "is_system_seeded", "applies_to_ic", "applies_to_ev")
    search_fields = ("name",)
    list_select_related = ("project",)


@admin.register(SubsystemStepProgress)
class SubsystemStepProgressAdmin(_ClubAdminOnlyMixin, admin.ModelAdmin):
    list_display = (
        "subsystem",
        "step_order",
        "lifecycle_step",
        "is_validation_step_override",
        "is_complete",
        "completed_at",
        "validated_by",
    )
    list_filter = ("lifecycle_step", "is_complete")
    search_fields = ("subsystem__name", "subsystem__code")
    list_select_related = ("subsystem", "lifecycle_step", "validated_by")


@admin.register(MemberSubsystem)
class MemberSubsystemAdmin(_ClubAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("member", "subsystem", "member_level", "start_date", "end_date")
    list_filter = ("subsystem", "member_level")
    search_fields = ("member__email", "member__first_name", "member__last_name")
    list_select_related = ("member", "subsystem")
