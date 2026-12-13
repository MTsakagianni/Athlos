"""Shared role checks for protected ATHLOS pages."""

def can_manage_catalogue(user):
    return not user.is_superuser and user.has_perm(
        "shop.manage_athlos_catalogue"
    )


def can_manage_users(user):
    return not user.is_superuser and user.has_perm(
        "auth.manage_athlos_users"
    )

def can_view_orders(user):
    return can_manage_users(user) or can_manage_catalogue(user)


def is_admin(user):
    if not user.is_authenticated or not user.is_active:
        return False

    return (
        user.is_superuser
        or user.groups.filter(name="Admin").exists()
    )


def can_access_coach_area(user):
    if not user.is_authenticated or not user.is_active:
        return False

    return (
        can_manage_users(user)
        or user.groups.filter(name="Coach").exists()
    )


COACH_AND_CATALOGUE = "Coach + Catalogue Manager"


def account_role(user):
    """Return the role shown in Manage Users and Edit User."""
    if user.is_superuser or user.is_staff:
        return "Developer"

    groups = {group.name for group in user.groups.all()}
    if "Owner" in groups:
        return "Owner"
    if {"Coach", "Catalogue Manager"}.issubset(groups):
        return COACH_AND_CATALOGUE
    if "Catalogue Manager" in groups:
        return "Catalogue Manager"
    if "Coach" in groups:
        return "Coach"
    return "User"


def assign_role(user, role):
    groups = user.groups.model.objects.in_bulk(
        ["User", "Coach", "Catalogue Manager", "Admin"], field_name="name",
    )
    selected_roles = {
        "User": (),
        "Coach": ("Coach",),
        "Catalogue Manager": ("Catalogue Manager",),
        COACH_AND_CATALOGUE: ("Coach", "Catalogue Manager"),
    }[role]

    user.groups.remove(groups["Admin"], groups["Coach"], groups["Catalogue Manager"])
    user.groups.add(groups["User"], *(groups[name] for name in selected_roles))

def can_view_analytics(user):
    if is_admin(user):
        return True

    return (
        user.is_authenticated
        and user.is_active
        and user.groups.filter(name="Owner").exists()
    )