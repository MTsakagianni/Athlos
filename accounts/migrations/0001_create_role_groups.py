from django.db import migrations


def create_role_groups(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    database = schema_editor.connection.alias

    for name in ("User", "Coach", "Admin"):
        Group.objects.using(database).get_or_create(name=name)


class Migration(migrations.Migration):

    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.RunPython(
            create_role_groups,
            reverse_code=migrations.RunPython.noop,
        ),
    ]