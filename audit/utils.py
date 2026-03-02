from .models import AuditLog

def get_client_ip(request):
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")

def log_action(request, action: str, resource: str = "", status: str = "OK"):
    AuditLog.objects.create(
        user=request.user if request.user.is_authenticated else None,
        action=action,
        resource=resource,
        status=status,
        ip_address=get_client_ip(request),
    )