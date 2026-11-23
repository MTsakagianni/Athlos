from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import ProductFilterForm
from .models import Category, Product, ProductVariant
from django.http import Http404, JsonResponse

from math import ceil
from django.db.models import Max


def product_list(request):
    categories = Category.objects.filter(parent__isnull=True)
    selected_category = None

    products = (
        Product.objects
        .filter(is_active=True)
        .select_related("brand", "category")
        .prefetch_related("images", "variants")
    )

    category_slug = request.GET.get("category", "").strip()
    search_query = request.GET.get("q", "").strip()
    form = ProductFilterForm(request.GET)

    if category_slug:
        selected_category = get_object_or_404(
            Category,
            slug=category_slug,
        )

        products = products.filter(
            Q(category=selected_category)
            | Q(category__parent=selected_category)
        )

    valid_filters = form.is_valid()
    min_price = None
    max_price = None

    if valid_filters:
        search_query = form.cleaned_data["q"]
        brand = form.cleaned_data["brand"]
        min_price = form.cleaned_data["min_price"]
        max_price = form.cleaned_data["max_price"]

        if search_query:
            products = products.filter(
                Q(name__icontains=search_query)
                | Q(brand__name__icontains=search_query)
            )

        if brand:
            products = products.filter(brand=brand)

    # Calculate the slider ceiling before applying price limits.
    highest_price = products.aggregate(
        highest=Max("price")
    )["highest"]

    price_ceiling = (
        max(1, ceil(highest_price))
        if highest_price is not None
        else 100
    )

    # Keep manually entered limits visible on the slider.
    price_ceiling = max(
        price_ceiling,
        min_price if min_price is not None else 0,
        max_price if max_price is not None else 0,
    )

    form.fields["max_price"].widget.attrs["placeholder"] = str(
        price_ceiling
    )

    if valid_filters:
        if min_price is not None:
            products = products.filter(price__gte=min_price)

        if max_price is not None:
            products = products.filter(price__lte=max_price)
    else:
        products = products.none()

    filter_params = request.GET.copy()
    filter_params.pop("category", None)

    favourite_keys = request.session.get("favourite_items", [])

    for product in products:
        all_variants = list(product.variants.all())
        product.has_variants = bool(all_variants)

        product.available_variants = [
            variant
            for variant in all_variants
            if variant.is_active and variant.stock > 0
        ]

        for variant in product.available_variants:
            variant.is_favourite = (
                f"variant_{variant.pk}" in favourite_keys
            )

        product.is_favourite = (
            f"product_{product.pk}" in favourite_keys
        )

    context = {
        "products": products,
        "categories": categories,
        "selected_category": selected_category,
        "search_query": search_query,
        "product_count": products.count(),
        "filter_form": form,
        "filter_query": filter_params.urlencode(),
        "price_ceiling": price_ceiling,
    }

    return render(request, "shop/product_list.html", context)


def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects
        .select_related("brand", "category")
        .prefetch_related("images", "variants"),
        slug=slug,
        is_active=True,
    )

    all_variants = list(product.variants.all())
    variants = [variant for variant in all_variants if variant.is_active]
    images = list(product.images.all())
    common_images = [image for image in images if image.variant_id is None]
    uses_sizes = product.variant_type == Product.VariantType.SIZE

    selected_variant = variants[0] if variants else None
    variant_sku = request.GET.get("variant", "").strip()

    if variant_sku:
        selected_variant = next(
            (variant for variant in variants if variant.sku == variant_sku),
            None,
        )

        if selected_variant is None:
            raise Http404("Product option not found.")

    main_image = next(iter(common_images), None)
    fallback_url = main_image.image.url if main_image else ""
    fallback_alt = (
        main_image.alt_text or product.name
        if main_image
        else product.name
    )

    favourite_keys = request.session.get("favourite_items", [])

    # Group variant photos in memory using the prefetched image collection.
    images_by_variant = {}

    for image in images:
        if image.variant_id is not None:
            images_by_variant.setdefault(image.variant_id, []).append(image)

    def build_gallery(primary_url, primary_alt, extra_images):
        gallery = []
        seen_urls = set()
        candidates = [(primary_url, primary_alt)]
        candidates.extend(
            (image.image.url, image.alt_text)
            for image in extra_images
        )

        # Keep the main photo first and omit repeated image URLs.
        for url, alt in candidates:
            if url and url not in seen_urls:
                gallery.append({"url": url, "alt": alt})
                seen_urls.add(url)

        return gallery

    common_gallery = build_gallery(
        fallback_url,
        fallback_alt,
        common_images,
    )
    galleries = {}

    for variant in variants:
        # Sizes share product photos; colours can have their own main image.
        if not uses_sizes and variant.image:
            variant.display_image_url = variant.image.url
            variant.display_alt = (
                variant.alt_text or f"{product.name} — {variant.name}"
            )
        else:
            variant.display_image_url = fallback_url
            variant.display_alt = fallback_alt

        variant.is_selected = variant == selected_variant
        variant.is_favourite = f"variant_{variant.pk}" in favourite_keys

        if uses_sizes:
            galleries[variant.sku] = common_gallery
        else:
            galleries[variant.sku] = build_gallery(
                variant.display_image_url,
                variant.display_alt,
                images_by_variant.get(variant.pk, []),
            )

    if selected_variant is not None:
        image_url = selected_variant.display_image_url
        image_alt = selected_variant.display_alt
        stock = selected_variant.stock
        favourite_key = f"variant_{selected_variant.pk}"
        gallery_images = galleries[selected_variant.sku]
    else:
        image_url = fallback_url
        image_alt = fallback_alt
        stock = 0 if all_variants else product.stock
        favourite_key = f"product_{product.pk}"
        gallery_images = common_gallery
        galleries[""] = common_gallery

        # A size selection must not change the product's saved state.
    if uses_sizes:
        favourite_key = f"product_{product.pk}"
    context = {
        "product": product,
        "variants": variants,
        "selected_variant": selected_variant,
        "image_url": image_url,
        "image_alt": image_alt,
        "stock": stock,
        "is_favourite": favourite_key in favourite_keys,
        "gallery_images": gallery_images,
        "variant_galleries": galleries,
        "uses_sizes": uses_sizes,
        "variant_label": product.get_variant_type_display(),
    }

    return render(request, "shop/product_detail.html", context)


@require_POST
def toggle_favourite(request, product_id):
    product = get_object_or_404(
        Product,
        pk=product_id,
        is_active=True,
    )

    is_async = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    variant_sku = request.POST.get("variant_sku", "").strip()

    error_message = None
    favourite_key = None

       # Sizes describe a purchase choice; colours identify a saved appearance.
    if product.variant_type == Product.VariantType.SIZE:
        favourite_key = f"product_{product.pk}"
        variant_sku = ""
    elif variant_sku:
        variant = product.variants.filter(
            sku=variant_sku,
            is_active=True,
        ).first()

        if variant is None:
            error_message = "Please select a valid option."
        else:
            favourite_key = f"variant_{variant.pk}"
    elif product.variants.exists():
        error_message = "Please choose an option first."
    else:
        favourite_key = f"product_{product.pk}"
    is_favourite = False

    if error_message is None:
        favourite_keys = request.session.get("favourite_items", [])

        if favourite_key in favourite_keys:
            favourite_keys.remove(favourite_key)
        else:
            favourite_keys.append(favourite_key)
            is_favourite = True

        request.session["favourite_items"] = favourite_keys

    if is_async:
        if error_message:
            return JsonResponse(
                {"ok": False, "error": error_message},
                status=400,
            )

        return JsonResponse({
            "ok": True,
            "is_favourite": is_favourite,
            "variant_sku": variant_sku,
            "product_level": favourite_key.startswith("product_"),
        })

    if error_message:
        messages.error(request, error_message)

    # Accept return addresses only from this site.
    next_url = request.POST.get("next", "")

    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(next_url)

    return redirect("shop:product_list")

def favourite_list(request):
    favourite_keys = request.session.get("favourite_items", [])

    # Parse saved identifiers once and ignore malformed session entries.
    saved_items = []

    for key in favourite_keys:
        prefix, separator, item_id = key.partition("_")

        if separator and item_id.isdecimal():
            if prefix in {"product", "variant"}:
                saved_items.append((prefix, int(item_id)))

    product_ids = [
        item_id
        for prefix, item_id in saved_items
        if prefix == "product"
    ]
    variant_ids = [
        item_id
        for prefix, item_id in saved_items
        if prefix == "variant"
    ]

    products = (
        Product.objects
        .filter(pk__in=product_ids, is_active=True)
        .select_related("brand")
        .prefetch_related("images", "variants")
    )

    variants = (
        ProductVariant.objects
        .filter(
            pk__in=variant_ids,
            is_active=True,
            product__is_active=True,
        )
        .select_related("product", "product__brand")
        .prefetch_related("product__images")
    )

    products_by_id = {product.pk: product for product in products}
    variants_by_id = {variant.pk: variant for variant in variants}

    rows = []

    for prefix, item_id in saved_items:
        variant = None
        needs_size = False

        if prefix == "variant":
            variant = variants_by_id.get(item_id)

            if variant is None:
                continue

            product = variant.product
            stock = variant.stock
        else:
            product = products_by_id.get(item_id)

            if product is None:
                continue

            needs_size = (
                product.variant_type == Product.VariantType.SIZE
            )
            product_variants = list(product.variants.all())

            # Colour products are saved through a specific colour variant.
            if product_variants and not needs_size:
                continue

            stock = (
                sum(
                    option.stock
                    for option in product_variants
                    if option.is_active
                )
                if needs_size
                else product.stock
            )

        # Product-level favourites use a photo shared by every size.
        image = next(
            (
                image
                for image in product.images.all()
                if image.variant_id is None
            ),
            None,
        )
        image_url = image.image.url if image else ""
        image_alt = image.alt_text if image else product.name

        if variant is not None and variant.image:
            image_url = variant.image.url
            image_alt = (
                variant.alt_text
                or f"{product.name} — {variant.name}"
            )

        rows.append({
            "product": product,
            "variant": variant,
            "stock": stock,
            "image_url": image_url,
            "image_alt": image_alt,
            "needs_size": needs_size,
        })

    return render(
        request,
        "shop/favourites.html",
        {"rows": rows},
    )