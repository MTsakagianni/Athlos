"""Shared role checks for protected ATHLOS pages."""

def can_manage_catalogue(user):
    return not user.is_superuser and user.has_perm(
        "shop.manage_athlos_catalogue"
    )


def can_manage_users(user):
    return not user.is_superuser and user.has_perm(
        "auth.manage_athlos_users"
    )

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
        is_admin(user)
        or user.groups.filter(name="Coach").exists()
    )


def account_role(user):
    if user.is_superuser or user.is_staff:
        return "Developer"

    groups = {group.name for group in user.groups.all()}
    for role in ("Owner", "Catalogue Manager", "Coach"):
        if role in groups:
            return role
    return "User"


def assign_role(user, role):
    groups = user.groups.model.objects.in_bulk(
        ["User", "Coach", "Catalogue Manager", "Admin"],
        field_name="name",
    )
    user.groups.remove(groups["Admin"], groups["Catalogue Manager"])

    # A coach can take on catalogue duties and retain Coach Workspace.
    if role == "User":
        user.groups.remove(groups["Coach"])

    user.groups.add(groups["User"], groups[role])