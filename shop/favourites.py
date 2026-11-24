"""Use one saved identifier for a shirt, regardless of its selected size."""

from .models import Product, ProductVariant


def favourite_key(product, variant=None):
    if variant is not None and product.variant_type != Product.VariantType.SIZE:
        return f"variant_{variant.pk}"
    return f"product_{product.pk}"


def get_favourite_keys(request):
    saved = request.session.get("favourite_items", [])
    identifiers = []
    for key in saved:
        if not isinstance(key, str):
            continue
        prefix, separator, item_id = key.partition("_")
        if separator and prefix in {"product", "variant"} and item_id.isdecimal():
            identifiers.append((prefix, int(item_id)))

    variants = {
        variant.pk: variant
        for variant in ProductVariant.objects.filter(
            pk__in=[item_id for prefix, item_id in identifiers if prefix == "variant"],
            product__is_active=True,
        ).select_related("product")
    }
    product_ids = [item_id for prefix, item_id in identifiers if prefix == "product"]
    active_products = set(Product.objects.filter(
        pk__in=product_ids, is_active=True,
    ).values_list("pk", flat=True))

    keys = []
    for prefix, item_id in identifiers:
        if prefix == "variant":
            variant = variants.get(item_id)
            if variant is None:
                continue
            # Even an old inactive size can resolve to its still-active shirt.
            if not variant.is_active and variant.product.variant_type != Product.VariantType.SIZE:
                continue
            key = favourite_key(variant.product, variant)
        elif item_id in active_products:
            key = f"product_{item_id}"
        else:
            continue
        if key not in keys:
            keys.append(key)

    # Migrate old session data once, preserving the user's saved order.
    if keys != saved:
        request.session["favourite_items"] = keys
    return keys
