from django.contrib.admin import AdminSite
from django.contrib.admin.apps import AdminConfig


class TechnicalAdminSite(AdminSite):
    def has_permission(self, request):
        return super().has_permission(request) and request.user.is_superuser


class TechnicalAdminConfig(AdminConfig):
    # Keep Django's automatic discovery of each app's admin.py.
    default_site = "config.technical_admin.TechnicalAdminSite"