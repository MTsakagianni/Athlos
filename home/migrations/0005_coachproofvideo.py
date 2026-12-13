import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("home", "0004_challengerecommendation")]

    operations = [
        migrations.CreateModel(
            name="CoachProofVideo",
            fields=[
                (
                    "question",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        primary_key=True,
                        related_name="stored_video",
                        serialize=False,
                        to="home.coachquestion",
                    ),
                ),
                ("content", models.BinaryField()),
            ],
        ),
    ]
