"""Restrict views to the appropriate ATHLOS roles."""

from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

from .roles import (
    can_access_coach_area,
    can_manage_catalogue,
    can_manage_users,
    is_admin,
)

def role_required(role_check, *, redirect_denied_page=True):
    def decorator(view_function):
        @wraps(view_function)
        def wrapped_view(request, *args, **kwargs):
            if not role_check(request.user):
                # Redirect page visits while preserving forbidden responses for actions and data.
                if redirect_denied_page and request.method in ("GET", "HEAD"):
                    messages.warning(request, "You do not have permission to access that page.")
                    return redirect("accounts:overview")

                raise PermissionDenied

            return view_function(request, *args, **kwargs)

        return login_required(wrapped_view)

    return decorator


admin_required = role_required(is_admin)
coach_required = role_required(can_access_coach_area)
catalogue_required = role_required(can_manage_catalogue)
owner_required = role_required(can_manage_users)