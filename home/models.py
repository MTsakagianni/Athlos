from django.conf import settings
from django.db import models

from pathlib import Path
from uuid import uuid4

from django.core.files.storage import FileSystemStorage

coach_video_storage = FileSystemStorage(
    location=settings.BASE_DIR / "private_coach_uploads",
)


def coach_video_path(instance, filename):
    extension = Path(filename).suffix.lower()
    return f"{uuid4().hex}{extension}"


class CoachQuestion(models.Model):
    member = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="athlos_questions",
    )
    coach = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="athlos_coach_inbox",
    )
    challenge_title = models.CharField(max_length=100)
    body = models.CharField(max_length=1000, blank=True)
    video = models.FileField(
        storage=coach_video_storage,
        upload_to=coach_video_path,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    reply = models.CharField(max_length=1000, blank=True)
    replied_at = models.DateTimeField(null=True, blank=True)
    reply_read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

class CoachProofVideo(models.Model):
    """Keep a private proof video alongside its coach question."""

    question = models.OneToOneField(
        CoachQuestion,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="stored_video",
    )
    content = models.BinaryField()


class ChallengeProgress(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="athlos_progress",
    )
    stop_number = models.PositiveSmallIntegerField()
    is_completed = models.BooleanField(default=False)
    last_opened_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "stop_number"],
                name="home_unique_user_challenge_progress",
            ),
        ]

class ChallengeRecommendation(models.Model):
    stop_number = models.PositiveSmallIntegerField(unique=True)
    products = models.ManyToManyField(
        "shop.Product",
        related_name="challenge_recommendations",
    )
    note = models.CharField(max_length=400, blank=True)
    coach = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="published_challenge_recommendations",
    )
    updated_at = models.DateTimeField(auto_now=True)