from django.conf import settings
from django.db import models

class AuditLog(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=200)
    resource = models.CharField(max_length=200, blank=True)
    status = models.CharField(max_length=30, default="OK")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.created_at} {self.user} {self.action} {self.status}"