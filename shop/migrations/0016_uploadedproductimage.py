import uuid

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("shop", "0015_productreview")]

    operations = [
        migrations.CreateModel(
            name="UploadedProductImage",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("content", models.BinaryField()),
                ("content_type", models.CharField(max_length=32)),
            ],
        ),
    ]
