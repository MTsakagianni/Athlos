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

    class Meta:
        ordering = ["-created_at", "-pk"]