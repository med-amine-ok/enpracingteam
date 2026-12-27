from django.contrib import admin

from .models import Project, ProjectMember, ProjectWizardDraft


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "code",
        "key",
        "project_type",
        "hierarchy_role",
        "parent_project",
        "related_technical_project",
        "org_unit",
        "status",
        "progress",
        "project_manager",
        "season",
    )
    list_filter = ("project_type", "hierarchy_role", "status", "season")
    search_fields = ("name", "code", "key")
    list_select_related = ("org_unit", "project_manager", "parent_project", "related_technical_project", "season")


@admin.register(ProjectMember)
class ProjectMemberAdmin(admin.ModelAdmin):
    list_display = (
        "member",
        "project",
        "role",
        "role_ref",
        "scope_type",
        "org_unit",
        "subsystem",
        "is_project_manager",
        "is_active",
        "start_date",
        "end_date",
    )
    list_filter = ("project", "scope_type", "is_project_manager", "is_active")
    search_fields = ("member__email", "member__first_name", "member__last_name", "role")
    list_select_related = ("member", "project", "role_ref", "org_unit", "subsystem", "assigned_by")


@admin.register(ProjectWizardDraft)
class ProjectWizardDraftAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "workflow_type",
        "status",
        "current_step",
        "version",
        "created_by",
        "committed_project",
        "updated_at",
    )
    list_filter = ("workflow_type", "status")
    search_fields = ("created_by__email", "idempotency_key", "committed_project__name")
    readonly_fields = ("id", "created_at", "updated_at", "committed_at")
    list_select_related = ("created_by", "committed_project")
