import re

from django.db import migrations
from django.utils.text import slugify


def lowercase_generated_skus(apps, schema_editor):
    product = apps.get_model("shop", "Product")
    products = product.objects.using(schema_editor.connection.alias)
    for pk, name, sku in products.exclude(sku__isnull=True).values_list("pk", "name", "sku"):
        if sku == sku.lower():
            continue
        base = (slugify(name).replace("_", "-") or "product").upper()
        suffix = re.search(r"-([0-9]+)$", sku)
        generated = sku == base[:50]
        if suffix and int(suffix.group(1)) >= 2:
            ending = suffix.group()
            generated = generated or sku == base[:50 - len(ending)] + ending
        if generated and not products.exclude(pk=pk).filter(sku__iexact=sku).exists():
            products.filter(pk=pk).update(sku=sku.lower())


class Migration(migrations.Migration):
    dependencies = [("shop", "0011_fill_product_sku")]
    operations = [migrations.RunPython(lowercase_generated_skus, migrations.RunPython.noop)]
