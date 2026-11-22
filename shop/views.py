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