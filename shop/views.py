from django.db.models import Q
from django.shortcuts import get_object_or_404, render

from .forms import ProductFilterForm
from .models import Category, Product


def product_list(request):
    categories = Category.objects.filter(parent__isnull=True)
    selected_category = None

    products = (
        Product.objects
        .filter(is_active=True)
        .select_related("brand", "category")
        .prefetch_related("images")
    )

    category_slug = request.GET.get("category", "").strip()
    form = ProductFilterForm(request.GET)
    search_query = request.GET.get("q", "").strip()

    if category_slug:
        selected_category = get_object_or_404(
            Category,
            slug=category_slug,
        )

        products = products.filter(
            Q(category=selected_category)
            | Q(category__parent=selected_category)
        )

    if form.is_valid():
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

        if min_price is not None:
            products = products.filter(price__gte=min_price)

        if max_price is not None:
            products = products.filter(price__lte=max_price)
    else:
        products = products.none()

    # Preserve search and filters when changing category.
    filter_params = request.GET.copy()
    filter_params.pop("category", None)

    context = {
        "products": products,
        "categories": categories,
        "selected_category": selected_category,
        "search_query": search_query,
        "product_count": products.count(),
        "filter_form": form,
        "filter_query": filter_params.urlencode(),
    }

    return render(request, "shop/product_list.html", context)

def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects
        .select_related("brand", "category")
        .prefetch_related("images"),
        slug=slug,
        is_active=True,
    )

    variants = list(product.variants.filter(is_active=True))
    selected_variant = variants[0] if variants else None

    variant_sku = request.GET.get("variant", "").strip()

    if variant_sku:
        selected_variant = get_object_or_404(
            product.variants,
            sku=variant_sku,
            is_active=True,
        )

    main_image = product.images.first()
    image_url = main_image.image.url if main_image else ""
    image_alt = main_image.alt_text if main_image else product.name
    stock = product.stock

    if selected_variant:
        stock = selected_variant.stock

        if selected_variant.image:
            image_url = selected_variant.image.url
            image_alt = (
                selected_variant.alt_text
                or f"{product.name} — {selected_variant.name}"
            )

    context = {
        "product": product,
        "variants": variants,
        "selected_variant": selected_variant,
        "image_url": image_url,
        "image_alt": image_alt,
        "stock": stock,
    }

    return render(request, "shop/product_detail.html", context)