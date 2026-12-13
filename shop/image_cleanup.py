from django.db import transaction
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from .models import ProductImage, ProductVariant, UploadedProductImage
from .uploaded_images import stored_image_id


def discard_unused_upload(name, using):
    key = stored_image_id(name)
    if key is None:
        return

    def delete_if_unused():
        # Keep imported or shared references, and leave all packaged files alone.
        if (ProductImage.objects.using(using).filter(image=name).exists()
                or ProductVariant.objects.using(using).filter(image=name).exists()):
            return
        UploadedProductImage.objects.using(using).filter(pk=key).delete()

    transaction.on_commit(delete_if_unused, using=using)


@receiver(pre_save, sender=ProductImage)
@receiver(pre_save, sender=ProductVariant)
def remove_replaced_upload(sender, instance, using, raw, update_fields, **kwargs):
    if raw or not instance.pk or (update_fields is not None and "image" not in update_fields):
        return
    previous = sender.objects.using(using).filter(pk=instance.pk).values_list("image", flat=True).first()
    if previous:
        instance._previous_uploaded_image = previous


@receiver(post_save, sender=ProductImage)
@receiver(post_save, sender=ProductVariant)
def cleanup_replaced_upload(sender, instance, using, raw, **kwargs):
    previous = instance.__dict__.pop("_previous_uploaded_image", None)
    if not raw and previous and previous != instance.image.name:
        discard_unused_upload(previous, using)


@receiver(post_delete, sender=ProductImage)
@receiver(post_delete, sender=ProductVariant)
def cleanup_deleted_upload(sender, instance, using, **kwargs):
    if instance.image:
        discard_unused_upload(instance.image.name, using)
