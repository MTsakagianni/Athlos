from urllib.parse import urlencode

from django.shortcuts import render
from django.urls import reverse
from django.templatetags.static import static

from shop.models import Product


# Curated coursework selection: preserve the chosen products and display order.
SPORTS_BEST_SELLERS = (
    ("optimum-nutrition-gold-standard-100-whey", "ON-GSW-CHO-900", "Gold Standard 100% Whey", "whey"),
    ("esn-ultrapure-creatine-monohydrate", "ESN-CREA-UNF-250", "Ultrapure Creatine Monohydrate", "creatine"),
    ("optimum-nutrition-amped-pre-workout-360g", "ON-AMPED-CITRUS-360", "AMPED Pre-Workout 360g", "amped"),
    ("animal-cuts-42-packs", "", "Cuts 42 Packs", "cuts"),
)


TRAINING_FEATURED = (
    ("rogue-s-2-squat-stand-20-infinity-matador", "products/athlete-dip-training.webp",
     "Adaptive athlete training on Rogue dip handles."),
    ("trx-home2-suspension-trainer", "products/trx-home2-training.webp",
     "Athlete squatting outdoors with a TRX suspension trainer."),
    ("corength-locking-doorway-pull-up-bar-6595-cm", "products/pull_up.png",
     "Woman doing a pull-up on a doorway pull-up bar."),
    ("adidas-training-mat-10mm", "",
     "Older athlete in a warrior pose on an Adidas training mat."),
)


def training_featured_products():
    products = (
        Product.objects.filter(
            slug__in=[slug for slug, _, _ in TRAINING_FEATURED],
            is_active=True,
        )
        .select_related("brand")
        .prefetch_related("images")
    )
    products_by_slug = {product.slug: product for product in products}
    cards = []

    for slug, image_path, image_alt in TRAINING_FEATURED:
        product = products_by_slug.get(slug)
        if product is None:
            continue
        if image_path:
            image = next(
                (photo for photo in product.images.all() if photo.image.name == image_path),
                None,
            )
            image_url = image.image.url if image else ""
        else:
            image_url = static("home/images/adidas-mat-yoga.webp")
        cards.append({
            "product": product,
            "display_name": product.name,
            "image_style": "training",
            "url": reverse("shop:product_detail", kwargs={"slug": product.slug}),
            "image_url": image_url,
            "image_alt": image_alt,
            "price": product.price,
        })

    return cards


# Variant SKUs keep each selected colour and its price linked together.
ORIGINALS_FEATURED = (
    ("athlos-heroine-backpack-25l", "ATH-BPK25-SND", "Heroine Backpack 25L — Sand", ""),
    ("athlos-squat-training-tank", "", "Squat Training Tank", "home/images/athlos-squat-tank.webp"),
    ("athlos-thermal-tumbler-12l", "ATH-TMB1200-CRM", "Thermal Tumbler 1.2L — Pearl Cream", ""),
    ("athlos-training-towel-50-100-cm", "ATH-TWL50100-COB", "Do Not Disturb Training Towel", ""),
)


def originals_featured_products():
    products = Product.objects.filter(
        slug__in=[row[0] for row in ORIGINALS_FEATURED], is_active=True,
    ).select_related("brand").prefetch_related("images", "variants")
    by_slug = {product.slug: product for product in products}
    cards = []
    for slug, sku, display_name, static_image in ORIGINALS_FEATURED:
        product = by_slug.get(slug)
        if product is None:
            continue
        variant = next((v for v in product.variants.all() if v.sku == sku and v.is_active), None)
        # Do not silently substitute a different colour when a selection is retired.
        if sku and variant is None:
            continue
        photos = list(product.images.all())
        photo = next((photo for photo in photos if variant and photo.variant_id == variant.pk), None)
        image_url = variant.image.url if variant and variant.image else ""
        image_alt = variant.alt_text if variant else product.name
        if slug == "athlos-training-towel-50-100-cm" and photo:
            image_url, image_alt = photo.image.url, photo.alt_text
        if static_image:
            image_url = static(static_image)
            image_alt = "Blue ATHLOS tank with When life gets heavy squat that shit slogan."
        url = reverse("shop:product_detail", kwargs={"slug": slug})
        if variant:
            url += "?" + urlencode({"variant": variant.sku})
        cards.append({
            "product": product, "display_name": display_name,
            "image_style": "originals-towel" if slug == "athlos-training-towel-50-100-cm" else "originals",
            "url": url, "image_url": image_url, "image_alt": image_alt or product.name,
            "price": variant.effective_price if variant else product.price,
        })
    return cards


def index(request):
    """Display the home page with curated catalogue selections."""
    products = (
        Product.objects.filter(
            slug__in=[slug for slug, _, _, _ in SPORTS_BEST_SELLERS],
            is_active=True,
        )
        .select_related("brand")
        .prefetch_related("images", "variants")
    )
    products_by_slug = {product.slug: product for product in products}
    best_sellers = []

    for slug, sku, display_name, image_style in SPORTS_BEST_SELLERS:
        product = products_by_slug.get(slug)
        if product is None:
            continue
        variants = [option for option in product.variants.all() if option.is_active]
        variant = next((option for option in variants if option.sku == sku), None)
        # A retired selection falls back to another active option of this product.
        if sku and variant is None:
            variant = next(iter(variants), None)
        image = next(
            (photo for photo in product.images.all() if photo.variant_id is None),
            None,
        )
        image_url = image.image.url if image else ""
        image_alt = image.alt_text if image else product.name
        url = reverse("shop:product_detail", kwargs={"slug": product.slug})
        if variant is not None:
            if variant.image:
                image_url = variant.image.url
                image_alt = variant.alt_text or product.name
            # SKU links ensure the displayed photo and price open the same option.
            url += "?" + urlencode({"variant": variant.sku})
        # The home-only cutout removes the grey surround without changing catalogue photos.
        if image_style == "creatine" and variant and variant.sku == sku:
            image_url = static("home/images/esn-creatine-250g-cutout.webp")
        best_sellers.append({
            "product": product,
            "display_name": display_name,
            "image_style": image_style,
            "url": url,
            "image_url": image_url,
            "image_alt": image_alt,
            "price": variant.effective_price if variant else product.price,
        })

    return render(request, "home/index.html", {
        "sports_best_sellers": best_sellers,
        "training_featured": training_featured_products(),
        "originals_featured": originals_featured_products(),
    })
