from urllib.parse import urlencode

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

from shop.favourites import favourite_key, get_favourite_keys
from shop.models import Product

from .cart import Cart
from .forms import AddToCartForm, CheckoutDeliveryForm
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required

from secrets import token_hex

from django.db import transaction

from .models import Order, OrderItem
from django.db.models import Prefetch

from django.contrib.auth import login

from accounts.forms import LoginForm, RegistrationForm
from accounts.roles import assign_role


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

        # Reuse the Django drawer template for both full pages and AJAX adds.
        return JsonResponse({
            "ok": True,
            "cart_quantity": len(cart),
            "mini_cart_html": render_to_string(
                "cart/mini_cart.html",
                request=request,
            ),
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

def _checkout_rows_snapshot(rows):
    return sorted(
        [row["key"], row["quantity"], str(row["unit_price"])]
        for row in rows
    )


def _place_checkout_order(request, cart, rows, details, token):
    customer = request.user if request.user.is_authenticated else None
    delivery_fee = CheckoutDeliveryForm.DELIVERY_FEES[details["delivery_method"]]

    # The checkout token makes a retry reuse the same order and its line items.
    with transaction.atomic():
        order, created = Order.objects.get_or_create(
            checkout_token=token,
            user=customer,
            defaults={
                "total": cart.get_total(rows) + delivery_fee,
                "payment_method": details["payment_method"],
                "delivery_details": {
                    **details,
                    "full_name": f"{details['first_name']} {details['last_name']}",
                    "delivery_fee": str(delivery_fee),
                },
            },
        )

        if created:
            items = []
            for row in rows:
                product = row["product"]
                variant = row["variant"]
                items.append(OrderItem(
                    order=order,
                    product=product,
                    category=product.category,
                    product_name=product.name,
                    variant_name=variant.name if variant else "",
                    sku=(variant.sku if variant else product.sku) or "",
                    quantity=row["quantity"],
                    unit_price=row["unit_price"],
                ))
            OrderItem.objects.bulk_create(items)

    cart.clear()
    request.session.pop("checkout_token", None)
    request.session.pop("pending_card_checkout", None)
    request.session.pop("cart_last_removed", None)
    if customer is None:
        request.session["guest_order_confirmation_id"] = order.pk
        return redirect("cart:guest_order_confirmation")

    messages.success(request, f"Order #{order.pk} placed successfully.")
    return redirect("cart:orders")

@require_http_methods(["GET"])
def guest_order_confirmation(request):
    order_id = request.session.get("guest_order_confirmation_id")
    if order_id is None:
        return redirect("cart:detail")

    order = get_object_or_404(Order, pk=order_id, user__isnull=True)
    return render(request, "cart/guest_order_confirmation.html", {"order": order})


def _checkout_account(request, rows, cart_total):
    if request.method == "POST":
        mode = request.POST.get("account_action")
        if mode not in {"register", "login"}:
            return redirect("cart:checkout")

        data = request.POST
    else:
        mode = "login" if request.GET.get("account") == "login" else "register"
        data = None

    if mode == "login":
        form = LoginForm(request, data=data)
    else:
        form = RegistrationForm(data)

    if request.method == "POST" and form.is_valid():
        if mode == "register":
            with transaction.atomic():
                user = form.save()
                assign_role(user, "User")

            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        else:
            login(request, form.get_user())

        return redirect("cart:checkout")

    return render(request, "cart/checkout_account.html", {
        "account_mode": mode,
        "account_form": form,
        "rows": rows,
        "cart_total": cart_total,
    })


@require_http_methods(["GET", "POST"])
def checkout(request):
    cart = Cart(request)
    rows = cart.get_rows()

    if not rows:
        return redirect("cart:detail")
    if not request.user.is_authenticated:
        account_mode = (
            request.POST.get("account_action")
            if request.method == "POST"
            else request.GET.get("account")
        )
        if account_mode in {"register", "login"}:
            return _checkout_account(request, rows, cart.get_total(rows))

    customer = request.user if request.user.is_authenticated else None

    session_token = request.session.get("checkout_token")
    if not session_token:
        session_token = token_hex(16)
        request.session["checkout_token"] = session_token

    pending = request.session.get("pending_card_checkout") or {}
    initial = {
        "first_name": customer.first_name if customer else "",
        "last_name": customer.last_name if customer else "",
        "email": customer.email if customer else "",
    }

    customer_id = customer.pk if customer else None
    if pending.get("user_id") == customer_id and pending.get("token") == session_token:
        initial.update(pending["details"])

    delivery_form = CheckoutDeliveryForm(
        request.POST if request.method == "POST" else None,
        initial=initial,
    )

    if request.method == "POST":
        if request.POST.get("checkout_token") != session_token:
            messages.info(request, "Review your cart before placing an order.")
            return redirect("cart:detail")

        if delivery_form.is_valid():
            if any(not row["is_available"] for row in rows):
                messages.error(request, "An item is unavailable. Please review your cart.")
                return redirect("cart:detail")

            details = delivery_form.cleaned_data
            if details["payment_method"] == "card":
                request.session["pending_card_checkout"] = {
                    "user_id": customer_id,
                    "token": session_token,
                    "details": details,
                    "rows": _checkout_rows_snapshot(rows),
                }
                return redirect("cart:card_payment")

            return _place_checkout_order(request, cart, rows, details, session_token)

    return render(request, "cart/checkout.html", {
        "rows": rows,
        "cart_total": cart.get_total(rows),
        "checkout_token": session_token,
        "delivery_form": delivery_form,
        "delivery_fees": CheckoutDeliveryForm.DELIVERY_FEES,
    })


@require_http_methods(["GET", "POST"])
def card_payment(request):
    pending = request.session.get("pending_card_checkout") or {}
    token = request.session.get("checkout_token")

    customer_id = request.user.pk if request.user.is_authenticated else None
    if not token or pending.get("token") != token or pending.get("user_id") != customer_id:
        return redirect("cart:checkout")

    cart = Cart(request)
    rows = cart.get_rows()
    if not rows or any(not row["is_available"] for row in rows):
        messages.error(request, "An item is unavailable. Please review your cart.")
        return redirect("cart:detail")

    if _checkout_rows_snapshot(rows) != pending["rows"]:
        messages.info(request, "Your cart changed. Please review it before continuing.")
        return redirect("cart:detail")

    details = pending["details"]
    delivery_fee = CheckoutDeliveryForm.DELIVERY_FEES[details["delivery_method"]]
    customer = request.user if request.user.is_authenticated else None

    if request.method == "POST":
        if request.POST.get("checkout_token") != token:
            return redirect("cart:checkout")

        return _place_checkout_order(request, cart, rows, details, token)

    return render(request, "cart/card_payment.html", {
        "checkout_token": token,
        "payment_total": cart.get_total(rows) + delivery_fee,
    })


def _order_item_variant(item):
    if item.product is None or not item.sku:
        return None

    return next(
        (variant for variant in item.product.variants.all() if variant.sku == item.sku),
        None,
    )


def _can_reorder_item(item, variant):
    product = item.product

    if product is None or not product.is_active:
        return False

    if variant is not None:
        return variant.is_active and variant.stock > 0

    return not item.variant_name and not product.variants.all() and product.stock > 0


def _order_item_image(item, variant):
    if item.product is None:
        return ""

    if variant is not None and variant.image:
        return variant.image.url

    images = item.product.images.all()

    if variant is not None:
        variant_image = next(
            (image for image in images if image.variant_id == variant.pk),
            None,
        )
        if variant_image is not None:
            return variant_image.image.url

    main_image = next((image for image in images if image.variant_id is None), None)
    return main_image.image.url if main_image is not None else ""


@login_required
def order_history(request):
    sort = "oldest" if request.GET.get("sort") == "oldest" else "newest"
    ordering = ("created_at", "pk") if sort == "oldest" else ("-created_at", "-pk")
    open_order = request.GET.get("open", "")
    reorder_feedback = request.session.pop("order_again_feedback", {})

    items = OrderItem.objects.select_related("product").prefetch_related(
        "product__variants",
        "product__images",
    )
    orders = (
        Order.objects.filter(user=request.user)
        .order_by(*ordering)
        .prefetch_related(Prefetch("items", queryset=items))
    )

    for order in orders:
        order.is_open = str(order.pk) == open_order

        for item in order.items.all():
            variant = _order_item_variant(item)
            item.image_url = _order_item_image(item, variant)
            item.can_reorder = _can_reorder_item(item, variant)

    return render(request, "cart/orders.html", {
        "orders": orders,
        "sort": sort,
        "reorder_feedback": reorder_feedback,
    })


@login_required
@require_POST
def order_again(request, item_id):
    item = get_object_or_404(
        OrderItem.objects.select_related("product").prefetch_related("product__variants"),
        pk=item_id,
        order__user=request.user,
    )
    variant = _order_item_variant(item)
    error = ""

    if not _can_reorder_item(item, variant):
        error = "This item or option is currently unavailable."
    else:
        try:
            Cart(request).add(product=item.product, quantity=1, variant=variant)
        except ValueError as exc:
            error = str(exc)

    request.session["order_again_feedback"] = {
        "item_id": item.pk,
        "message": error or "Added to your cart.",
        "is_error": bool(error),
    }

    sort = "oldest" if request.POST.get("sort") == "oldest" else "newest"
    query = urlencode({"sort": sort, "open": item.order_id})
    return redirect(f"{reverse('cart:orders')}?{query}#order-item-{item.pk}")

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
