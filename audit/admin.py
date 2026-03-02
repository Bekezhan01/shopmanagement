from django.contrib import admin
from .models import AuditLog

@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user", "action", "resource", "status", "ip_address")
    search_fields = ("action", "resource", "user__username")
    list_filter = ("status", "created_at")