from rest_framework.permissions import BasePermission

def in_group(user, name: str) -> bool:
    return user.is_authenticated and user.groups.filter(name=name).exists()

class IsAdminOrManager(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_superuser or in_group(request.user, "Manager")

class IsWarehouseOrManager(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_superuser or in_group(request.user, "Manager") or in_group(request.user, "Warehouse")