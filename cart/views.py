from urllib.parse import urlencode

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from shop.favourites import favourite_key, get_favourite_keys
from shop.models import Product

from .cart import Cart
from .forms import AddToCartForm
from django.http import JsonResponse


@require_POST
def cart_add(request, product_id):
    product = get_object_or_404(
        Product,
        pk=product_id,
        is_active=True,
    )

    is_async = request.headers.get("X-Requested-With") == "XMLHttpRequest"

    form = AddToCartForm(request.POST)
    variant = None
    error_message = None
    cart = Cart(request)

    if form.is_valid():
        quantity = form.cleaned_data["quantity"]
        variant_sku = form.cleaned_data["variant_sku"]

        if variant_sku:
            variant = product.variants.filter(
                sku=variant_sku,
                is_active=True,
            ).first()

            if variant is None:
                error_message = "Please select a valid product option."

        if error_message is None:
            try:
                cart.add(
                    product=product,
                    quantity=quantity,
                    variant=variant,
                )
            except ValueError as error:
                error_message = str(error)
    else:
        error_message = (
            "Please enter a whole-number quantity between 1 and 99."
        )

    if is_async:
        if error_message:
            return JsonResponse(
                {"ok": False, "error": error_message},
                status=400,
            )

        return JsonResponse({
            "ok": True,
            "cart_quantity": len(cart),
        })

    if error_message:
        messages.error(request, error_message)

    if request.POST.get("return_to") == "favourites":
        return redirect("shop:favourites")

    if request.POST.get("return_to") == "shop":
        return redirect(request.session.get("last_catalogue_url", reverse("shop:product_list")))

    product_url = reverse(
        "shop:product_detail",
        kwargs={"slug": product.slug},
    )

    if variant is not None:
        product_url += "?" + urlencode({"variant": variant.sku})

    return redirect(product_url)

def cart_detail(request):
    cart = Cart(request)
    rows = cart.get_rows()

    favourite_keys = get_favourite_keys(request)

    for row in rows:
        row["is_favourite"] = favourite_key(row["product"], row["variant"]) in favourite_keys
        row["max_quantity"] = max(1, min(row["stock"], 99))

    removed_item = request.session.get("cart_last_removed") or {}

    context = {
        "rows": rows,
        "cart_total": cart.get_total(rows),
        "can_undo": bool(removed_item),
        "removed_item_label": removed_item.get("label", "Item"),
    }

    return render(request, "cart/detail.html", context)


@require_POST
def cart_update(request, key):
    cart = Cart(request)
    form = AddToCartForm(request.POST)

    row = next(
        (item for item in cart.get_rows() if item["key"] == key),
        None,
    )

    if row is None:
        messages.error(request, "This item is no longer in your cart.")
    elif not form.is_valid():
        messages.error(
            request,
            "Please enter a whole-number quantity between 1 and 99.",
        )
    else:
        quantity = form.cleaned_data["quantity"]

        if quantity > row["stock"]:
            messages.error(
                request,
                f"Only {row['stock']} units are currently available.",
            )
        else:
            cart.items[key]["quantity"] = quantity
            cart.save()
            
    return redirect("cart:detail")


@require_POST
def cart_remove(request, key):
    cart = Cart(request)
    item = cart.items.get(key)

    if item is not None:
        row = next(
            (row for row in cart.get_rows() if row["key"] == key),
            None,
        )

        removed_item = item.copy()

        # Keep the removed item's label available after redirects and refreshes.
        if row is not None:
            label = row["product"].name

            if row["variant"] is not None:
                label += f" — {row['variant'].name}"

            removed_item["label"] = label

        request.session["cart_last_removed"] = removed_item
        cart.remove(key)

    return redirect("cart:detail")

@require_POST
def cart_undo(request):
    removed_item = request.session.get("cart_last_removed")

    if removed_item is None:
        return redirect("cart:detail")

    product = Product.objects.filter(
        pk=removed_item["product_id"],
        is_active=True,
    ).first()

    if product is None:
        request.session.pop("cart_last_removed", None)
        messages.error(request, "This product is no longer available.")
        return redirect("cart:detail")

    variant = None

    if removed_item["variant_id"] is not None:
        variant = product.variants.filter(
            pk=removed_item["variant_id"],
            is_active=True,
        ).first()

        if variant is None:
            request.session.pop("cart_last_removed", None)
            messages.error(request, "This product option is no longer available.")
            return redirect("cart:detail")

    cart = Cart(request)

    try:
        cart.add(
            product=product,
            quantity=removed_item["quantity"],
            variant=variant,
        )
    except ValueError as error:
        messages.error(request, str(error))
    else:
        request.session.pop("cart_last_removed", None)

    return redirect("cart:detail")