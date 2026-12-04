from .roles import (
    can_access_coach_area,
    can_manage_catalogue,
    can_manage_users,
)


def administration_menu(request):
    return {
        "show_administration_link": can_manage_catalogue(request.user),
        "show_coach_link": can_access_coach_area(request.user),
        "show_user_management": can_manage_users(request.user),
    }