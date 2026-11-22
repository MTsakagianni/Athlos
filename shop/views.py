from django.shortcuts import render

from .models import Product


def product_list(request):
    products = (
        Product.objects
        .filter(is_active=True)
        .select_related("brand", "category")
        .prefetch_related("images")
    )

    return render(
        request,
        "shop/product_list.html",
        {"products": products},
    )