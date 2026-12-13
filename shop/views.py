from math import ceil

from django.contrib import messages
from django.db import connection
from django.db.models import (
    Case, DecimalField, Exists, F, IntegerField, Max, OuterRef, Q, Subquery, Value, When, Avg
)
from django.db.models.functions import Coalesce, Collate
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .favourites import favourite_key as build_favourite_key, get_favourite_keys
from .forms import ProductFilterForm, ProductReviewForm
from .models import Category, CategoryView, Favourite, Product, ProductVariant, ProductView, ProductReview

def product_list(request):
    name_collation = "C" if connection.vendor == "postgresql" else "BINARY"
    # Load subcategories together to avoid a query for each dropdown.
    categories = (
        Category.objects
        .filter(parent__isnull=True)
        .annotate(navigation_order=Case(
            When(slug="sports-nutrition", then=Value(0)),
            When(slug="training-equipment", then=Value(1)),
            When(slug="athlos-originals", then=Value(2)),
            default=Value(3), output_field=IntegerField(),
        ))
        .order_by("navigation_order", "name")
        .prefetch_related("subcategories")
    )
    selected_category = None

    products = (
        Product.objects
        .order_by(Collate("name", name_collation), "pk")
        .filter(is_active=True)
        .select_related("brand", "category__parent", "variant_type")
        .prefetch_related("images", "variants")
    )

    category_slug = request.GET.get("category", "").strip()
    search_query = request.GET.get("q", "").strip()
    form = ProductFilterForm(request.GET)

    if category_slug and request.GET.get("search_scope") != "all":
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
    if request.method == "GET" and valid_filters and selected_category is not None:
        CategoryView.objects.create(category=selected_category)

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

    # Resolve each active SKU price before calculating limits or filtering.
    priced_variants = (
        ProductVariant.objects
        .filter(product_id=OuterRef("pk"), is_active=True)
        .annotate(selling_price=Coalesce(
            "price", "product__price",
            output_field=DecimalField(max_digits=10, decimal_places=2),
        ))
    )
    products = products.annotate(
        catalogue_min_price=Coalesce(
            Subquery(priced_variants.order_by("selling_price").values("selling_price")[:1]),
            F("price"),
        ),
        catalogue_max_price=Coalesce(
            Subquery(priced_variants.order_by("-selling_price").values("selling_price")[:1]),
            F("price"),
        ),
    )
    highest_price = products.aggregate(highest=Max("catalogue_max_price"))["highest"]
    price_ceiling = max(1, ceil(highest_price)) if highest_price is not None else 100
    price_ceiling = max(
        price_ceiling,
        min_price if min_price is not None else 0,
        max_price if max_price is not None else 0,
    )
    form.fields["max_price"].widget.attrs["placeholder"] = str(price_ceiling)

    if not valid_filters:
        products = products.none()
    elif min_price is not None or max_price is not None:
        matching_variants = priced_variants
        base_price_match = Q(_has_variants=False)

        if min_price is not None:
            matching_variants = matching_variants.filter(selling_price__gte=min_price)
            base_price_match &= Q(price__gte=min_price)
        if max_price is not None:
            matching_variants = matching_variants.filter(selling_price__lte=max_price)
            base_price_match &= Q(price__lte=max_price)

        # Both bounds must match the same SKU, not two different package sizes.
        products = products.annotate(
            _has_variants=Exists(ProductVariant.objects.filter(product_id=OuterRef("pk"))),
            _matches_price=Exists(matching_variants),
        ).filter(base_price_match | Q(_matches_price=True))

    if valid_filters:
        # Remember the catalogue context, not an arbitrary external return URL.
        params = request.GET.copy()
        if selected_category is None:
            params.pop("category", None)
        for key in list(params):
            if key not in {"category", "q", "brand", "min_price", "max_price"}:
                params.pop(key)
        catalogue_url = request.path
        if params:
            catalogue_url += "?" + params.urlencode()
        request.session["last_catalogue_url"] = catalogue_url

    filter_params = request.GET.copy()
    # Carry only supported filters into category links.
    for key in list(filter_params):
        if key not in {"q", "brand", "min_price", "max_price"}:
            filter_params.pop(key)

    favourite_keys = get_favourite_keys(request)

    for product in products:
        all_variants = list(product.variants.all())
        active_variants = [variant for variant in all_variants if variant.is_active]
        # A single flavour needs only a weight selector.
        product.weight_only = (
            product.variant_type_id == Product.VariantType.FLAVOUR_WEIGHT
            and len({variant.flavour for variant in active_variants}) == 1
        )
        product.has_variants = bool(all_variants)
        matching_variants = [
            variant for variant in active_variants
            if (min_price is None or variant.effective_price >= min_price)
            and (max_price is None or variant.effective_price <= max_price)
        ]
        product.available_variants = [
            variant for variant in matching_variants if variant.stock > 0
        ]
        product.is_favourite = f"product_{product.pk}" in favourite_keys

        for variant in product.available_variants:
            variant.is_favourite = build_favourite_key(product, variant) in favourite_keys

        # Colours and combinations can start with a SKU; sizes stay unselected.
        product.selected_variant = (
            product.available_variants[0]
            if product.available_variants and product.variant_type_id != Product.VariantType.SIZE
            else None
        )
        product.favourite_variant = product.selected_variant
        product.card_is_favourite = (
            product.selected_variant.is_favourite
            if product.selected_variant else product.is_favourite
        )
        product.can_purchase = (
            bool(product.available_variants)
            if product.has_variants else product.stock > 0
        )
        product.display_price = (
            product.selected_variant.effective_price
            if product.selected_variant else min(
                (variant.effective_price for variant in matching_variants),
                default=product.catalogue_min_price,
            )
        )

        common_image = next(
            (image for image in product.images.all() if image.variant_id is None),
            None,
        )
        product.card_image_url = common_image.image.url if common_image else ""
        product.card_image_alt = common_image.alt_text if common_image else product.name
        if product.selected_variant and product.selected_variant.image:
            product.card_image_url = product.selected_variant.image.url
            product.card_image_alt = (
                product.selected_variant.alt_text
                or f"{product.name} — {product.selected_variant.name}"
            )

    recommended_products = []
    filters_applied = (
        selected_category is not None
        or bool(search_query)
        or bool(request.GET.get("brand"))
        or min_price is not None
        or max_price is not None
    )

    # Recommend from recent view categories on the unfiltered catalogue only.
    if request.user.is_authenticated and valid_filters and not filters_applied:
        viewed_products = list(
            ProductView.objects.filter(user=request.user, product__is_active=True)
            .order_by("-viewed_at", "-pk")
            .values_list("product_id", "product__category_id")
        )
        viewed_ids = {product_id for product_id, _ in viewed_products}
        recent_category_ids = list(dict.fromkeys(
            category_id for _, category_id in viewed_products[:5]
        ))

        for category_id in recent_category_ids:
            recommended_products.extend(
                product for product in products
                if product.category_id == category_id and product.pk not in viewed_ids
            )
            if len(recommended_products) >= 4:
                break

        recommended_products = recommended_products[:4]

    context = {
        "products": products,
        "recommended_products": recommended_products,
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
        .select_related("brand", "category__parent", "variant_type")
        .prefetch_related("images", "variants"),
        slug=slug,
        is_active=True,
    )

    all_variants = list(product.variants.all())
    variants = [variant for variant in all_variants if variant.is_active]
    images = list(product.images.all())
    common_images = [image for image in images if image.variant_id is None]
    uses_sizes = product.variant_type_id == Product.VariantType.SIZE
    uses_combinations = (
        product.variant_type_id == Product.VariantType.FLAVOUR_WEIGHT
    )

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
        (main_image.alt_text or product.name) if main_image else product.name
    )
    favourite_keys = get_favourite_keys(request)
    images_by_variant = {}

    for image in images:
        if image.variant_id is not None:
            images_by_variant.setdefault(image.variant_id, []).append(image)

    def build_gallery(primary_url, primary_alt, extra_images):
        gallery = []
        seen_urls = set()
        candidates = [(primary_url, primary_alt)]
        candidates.extend(
            (image.image.url, image.alt_text) for image in extra_images
        )

        # A main photo may also occur in the gallery's extra images.
        for url, alt in candidates:
            if not url:
                continue

            photo_key = url.replace("/products/variants/", "/products/", 1)
            if photo_key in seen_urls:
                continue

            gallery.append({"url": url, "alt": alt})
            seen_urls.add(photo_key)
        return gallery

    common_gallery = build_gallery(fallback_url, fallback_alt, common_images)
    variant_main_paths = {
        variant.image.name.replace("products/variants/", "products/", 1)
        for variant in all_variants
        if variant.image
    }

    shared_images = [
        photo for photo in common_images
        if photo.image.name.replace("products/variants/", "products/", 1)
        not in variant_main_paths
    ]
    galleries = {"": common_gallery}

    for variant in variants:
        if not uses_sizes and variant.image:
            variant.display_image_url = variant.image.url
            variant.display_alt = (
                variant.alt_text or f"{product.name} — {variant.name}"
            )
        else:
            variant.display_image_url = fallback_url
            variant.display_alt = fallback_alt

        variant.is_selected = variant == selected_variant
        variant.is_favourite = build_favourite_key(product, variant) in favourite_keys
        variant.weight_label = (
            f"{variant.weight_grams // 1000} kg"
            if variant.weight_grams and variant.weight_grams % 1000 == 0
            else f"{variant.weight_grams} g"
        )

        # Sizes share photos; other options can supply their own gallery.
        variant_images = images_by_variant.get(variant.pk, [])
        galleries[variant.sku] = build_gallery(
            variant.display_image_url,
            variant.display_alt,
            [*variant_images, *shared_images],
        )
        

    if selected_variant is not None:
        image_url = selected_variant.display_image_url
        image_alt = selected_variant.display_alt
        stock = selected_variant.stock
        favourite_key = f"variant_{selected_variant.pk}"
        gallery_images = galleries[selected_variant.sku]
        display_price = selected_variant.effective_price
    else:
        image_url = fallback_url
        image_alt = fallback_alt
        stock = 0 if all_variants else product.stock
        favourite_key = f"product_{product.pk}"
        gallery_images = common_gallery
        display_price = product.price

    if uses_sizes:
        favourite_key = f"product_{product.pk}"

    # Build both selectors from the same active SKU collection.
    option_groups = []
    if uses_combinations:
        flavours = list(dict.fromkeys(variant.flavour for variant in variants))
        weights = sorted({variant.weight_grams for variant in variants})
        weight_labels = {
            variant.weight_grams: variant.weight_label for variant in variants
        }
        option_groups = [
            {
                "name": "flavour",
                "label": "Flavour",
                "selected": selected_variant.flavour if selected_variant else "",
                "choices": [{"value": value, "label": value} for value in flavours],
            },
            {
                "name": "weight",
                "label": "Weight",
                "selected": selected_variant.weight_grams if selected_variant else None,
                "choices": [
                    {"value": value, "label": weight_labels[value]}
                    for value in weights
                ],
            },
        ]

    context = {
        "product": product,
        "variants": variants,
        "selected_variant": selected_variant,
        "image_url": image_url,
        "image_alt": image_alt,
        "stock": stock,
        "max_quantity": max(1, min(stock, 99)),
        "display_price": display_price,
        "is_favourite": favourite_key in favourite_keys,
        "gallery_images": gallery_images,
        "variant_galleries": galleries,
        "uses_sizes": uses_sizes,
        "uses_combinations": uses_combinations,
        "option_groups": [
            group for group in option_groups
            if len(group["choices"]) > 1
        ],
        "variant_label": (
            "Weight" if uses_combinations and len(flavours) == 1
            else product.get_variant_type_display()
        ),
    }

    if request.method == "GET" and request.user.is_authenticated:
        ProductView.objects.update_or_create(
            user=request.user,
            product=product,
        )

    context.update(product_review_context(product, request.user))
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
    if product.variant_type_id == Product.VariantType.SIZE:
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
        if request.user.is_authenticated:
            # The key comes from the validated product or variant above.
            variant_id = (
                int(favourite_key.split("_", 1)[1])
                if favourite_key.startswith("variant_")
                else None
            )

            saved_favourite, created = Favourite.objects.get_or_create(
                user=request.user,
                product=product,
                variant_id=variant_id,
            )

            if created:
                is_favourite = True
            else:
                saved_favourite.delete()
        else:
            favourite_keys = get_favourite_keys(request)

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
    favourite_keys = get_favourite_keys(request)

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
                product.variant_type_id == Product.VariantType.SIZE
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
            "display_price": (
                variant.effective_price if variant is not None else product.price
            ),
        })

    return render(
        request,
        "shop/favourites.html",
        {"rows": rows},
    )

def product_review_context(product, user):
    reviews = ProductReview.objects.filter(product=product).select_related("user")
    my_review = reviews.filter(user=user).first() if user.is_authenticated else None

    return {
        "product": product,
        "reviews": reviews,
        "review_average": reviews.aggregate(average=Avg("rating"))["average"],
        "my_review": my_review,
        "review_choices": range(1, 6),
    }

@require_POST
def save_product_review(request, slug):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Log in to write a review."}, status=401)

    product = get_object_or_404(Product, slug=slug, is_active=True)
    form = ProductReviewForm(request.POST)

    if not form.is_valid():
        return JsonResponse({"errors": form.errors.get_json_data()}, status=400)

    _, created = ProductReview.objects.update_or_create(
        product=product,
        user=request.user,
        defaults=form.cleaned_data,
    )

    html = render_to_string(
        "shop/_product_reviews.html",
        product_review_context(product, request.user),
        request=request,
    )
    return JsonResponse({"html": html}, status=201 if created else 200)
