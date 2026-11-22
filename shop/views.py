from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import ProductFilterForm
from .models import Category, Product, ProductVariant
from django.http import JsonResponse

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

    variants = [
        variant
        for variant in all_variants
        if variant.is_active
    ]

    selected_variant = variants[0] if variants else None
    variant_sku = request.GET.get("variant", "").strip()

    if variant_sku:
        selected_variant = get_object_or_404(
            product.variants,
            sku=variant_sku,
            is_active=True,
        )

    main_image = next(iter(product.images.all()), None)
    fallback_url = main_image.image.url if main_image else ""
    fallback_alt = main_image.alt_text if main_image else product.name

    favourite_keys = request.session.get("favourite_items", [])

    for variant in variants:
        variant.display_image_url = (
            variant.image.url if variant.image else fallback_url
        )
        variant.display_alt = (
            variant.alt_text
            or f"{product.name} — {variant.name}"
        )
        variant.is_selected = variant.pk == selected_variant.pk
        variant.is_favourite = (
            f"variant_{variant.pk}" in favourite_keys
        )

    image_url = fallback_url
    image_alt = fallback_alt
    stock = product.stock
    favourite_key = f"product_{product.pk}"

    if selected_variant is not None:
        stock = selected_variant.stock
        favourite_key = f"variant_{selected_variant.pk}"

        if selected_variant.image:
            image_url = selected_variant.image.url
            image_alt = (
                selected_variant.alt_text
                or f"{product.name} — {selected_variant.name}"
            )
    elif all_variants:
        stock = 0

    context = {
        "product": product,
        "variants": variants,
        "selected_variant": selected_variant,
        "image_url": image_url,
        "image_alt": image_alt,
        "stock": stock,
        "is_favourite": favourite_key in favourite_keys,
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

    if variant_sku:
        variant = product.variants.filter(
            sku=variant_sku,
            is_active=True,
        ).first()

        if variant is None:
            error_message = "Please select a valid colour."
        else:
            favourite_key = f"variant_{variant.pk}"
    elif product.variants.exists():
        error_message = "Please choose a colour first."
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
        })

    if error_message:
        messages.error(request, error_message)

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

    product_ids = []
    variant_ids = []

    for key in favourite_keys:
        prefix, separator, item_id = key.partition("_")

        if not separator or not item_id.isdecimal():
            continue

        if prefix == "product":
            product_ids.append(int(item_id))
        elif prefix == "variant":
            variant_ids.append(int(item_id))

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

    products_by_id = {
        product.pk: product
        for product in products
    }

    variants_by_id = {
        variant.pk: variant
        for variant in variants
    }

    rows = []

    for key in favourite_keys:
        prefix, separator, item_id = key.partition("_")

        if not separator or not item_id.isdecimal():
            continue

        variant = None

        if prefix == "variant":
            variant = variants_by_id.get(int(item_id))

            if variant is None:
                continue

            product = variant.product
            stock = variant.stock
        elif prefix == "product":
            product = products_by_id.get(int(item_id))

            if product is None or product.variants.all():
                continue

            stock = product.stock
        else:
            continue

        image = next(iter(product.images.all()), None)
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
        })

    return render(
        request,
        "shop/favourites.html",
        {"rows": rows},
    )