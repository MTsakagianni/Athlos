from django.db import migrations


def configure_business_roles(apps, schema_editor):
    alias = schema_editor.connection.alias
    groups = apps.get_model("auth", "Group").objects.using(alias)
    permissions = apps.get_model("auth", "Permission").objects.using(alias)
    content_types = apps.get_model("contenttypes", "ContentType").objects.using(alias)

    manager, _ = groups.get_or_create(name="Catalogue Manager")
    owner, _ = groups.get_or_create(name="Owner")

    # Preserve catalogue access for existing ATHLOS administrators.
    legacy_admin = groups.filter(name="Admin").first()
    if legacy_admin:
        manager.user_set.add(*legacy_admin.user_set.using(alias).all())

    product_type, _ = content_types.get_or_create(
        app_label="shop", model="product"
    )
    user_type, _ = content_types.get_or_create(
        app_label="auth", model="user"
    )

    catalogue_permission, _ = permissions.get_or_create(
        content_type=product_type,
        codename="manage_athlos_catalogue",
        defaults={"name": "Can manage the ATHLOS catalogue"},
    )
    users_permission, _ = permissions.get_or_create(
        content_type=user_type,
        codename="manage_athlos_users",
        defaults={"name": "Can manage ATHLOS users and business roles"},
    )

    manager.permissions.add(catalogue_permission)
    owner.permissions.add(catalogue_permission, users_permission)


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_create_role_groups"),
        ("shop", "0012_lowercase_generated_product_sku"),
    ]

    operations = [
        migrations.RunPython(
            configure_business_roles,
            reverse_code=migrations.RunPython.noop,
        ),
    ]