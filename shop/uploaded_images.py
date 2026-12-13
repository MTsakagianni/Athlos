"""Serve new catalogue uploads from the deployment database."""

from pathlib import PurePosixPath
from uuid import UUID

from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage
from django.http import Http404, HttpResponse
from django.urls import reverse
from django.views.decorators.http import require_safe

from .models import UploadedProductImage


IMAGE_TYPES = {
    ".gif": "image/gif",
    ".jpeg": "image/jpeg",
    ".jpg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


def stored_image_id(name):
    """Recognize generated database names while leaving legacy paths intact."""
    path = PurePosixPath(name)
    if path.parent != PurePosixPath("products/db-images"):
        return None
    try:
        return UUID(path.stem)
    except ValueError:
        return None


class CatalogueImageStorage(FileSystemStorage):
    def _save(self, name, content):
        suffix = PurePosixPath(name).suffix.lower()
        image = UploadedProductImage.objects.create(
            content=b"".join(content.chunks()),
            content_type=IMAGE_TYPES.get(suffix, "application/octet-stream"),
        )
        return f"products/db-images/{image.pk}{suffix}"

    def _open(self, name, mode="rb"):
        key = stored_image_id(name)
        if key is None:
            return super()._open(name, mode)
        try:
            image = UploadedProductImage.objects.get(pk=key)
        except UploadedProductImage.DoesNotExist as error:
            raise FileNotFoundError(name) from error
        return ContentFile(bytes(image.content), name=name)

    def exists(self, name):
        key = stored_image_id(name)
        if key is None:
            return super().exists(name)
        return UploadedProductImage.objects.filter(pk=key).exists()

    def size(self, name):
        key = stored_image_id(name)
        if key is None:
            return super().size(name)
        return len(UploadedProductImage.objects.values_list("content", flat=True).get(pk=key))

    def url(self, name):
        key = stored_image_id(name)
        if key is None:
            return super().url(name)
        return reverse("shop:uploaded_product_image", kwargs={"image_id": key})

    def delete(self, name):
        key = stored_image_id(name)
        if key is None:
            return super().delete(name)
        UploadedProductImage.objects.filter(pk=key).delete()


@require_safe
def uploaded_product_image(request, image_id):
    try:
        image = UploadedProductImage.objects.get(pk=image_id)
    except UploadedProductImage.DoesNotExist as error:
        raise Http404 from error

    response = HttpResponse(bytes(image.content), content_type=image.content_type)
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "public, max-age=3600"
    if image.content_type == "application/octet-stream":
        response["Content-Disposition"] = "attachment"
    return response
