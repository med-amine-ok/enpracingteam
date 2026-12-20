# apps/communication/admin.py
from django.contrib import admin

from .models import Announcement, MediaContact, Notification, NotificationLog


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ("title", "org_unit", "posted_by", "posted_at")
    list_filter = ("org_unit",)


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("member", "kind", "__str__", "actor", "is_read", "created_at")
    list_filter = ("kind", "is_read", "related_entity_type")


@admin.register(NotificationLog)
class NotificationLogAdmin(admin.ModelAdmin):
    """Read-only audit ledger for sent and failed notification e-mails."""

    list_display = (
        "sent_at",
        "status",
        "event_type",
        "recipient_email",
        "object_type",
        "object_id",
        "dedupe_key",
    )
    list_filter = ("status", "event_type", "object_type")
    search_fields = ("recipient_email", "subject", "dedupe_key", "error")
    readonly_fields = (
        "event_type",
        "recipient",
        "recipient_email",
        "cc_emails",
        "object_type",
        "object_id",
        "dedupe_key",
        "subject",
        "status",
        "error",
        "sent_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(MediaContact)
class MediaContactAdmin(admin.ModelAdmin):
    list_display = ("journalist_name", "channel_name", "handled_by")
