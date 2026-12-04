from django.db import migrations
from django.db.models import Q
from django.utils.text import slugify


def fill_product_sku(apps, schema_editor):
    Product = apps.get_model("shop", "Product")
    products = Product.objects.using(schema_editor.connection.alias)
    used = {
        sku.upper()
        for sku in products.exclude(sku__isnull=True).values_list("sku", flat=True)
        if sku
    }
    for product in products.filter(Q(sku__isnull=True) | Q(sku="")).order_by("pk"):
        base = (slugify(product.name).replace("_", "-") or "PRODUCT").upper()
        suffix = ""
        number = 1
        while f"{base[:50 - len(suffix)]}{suffix}" in used:
            number += 1
            suffix = f"-{number}"
        sku = f"{base[:50 - len(suffix)]}{suffix}"
        products.filter(pk=product.pk).update(sku=sku)
        used.add(sku)


class Migration(migrations.Migration):
    dependencies = [("shop", "0010_product_sku")]
    operations = [migrations.RunPython(fill_product_sku, migrations.RunPython.noop)]
