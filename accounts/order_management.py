from django import forms
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET

from cart.forms import CheckoutDeliveryForm
from cart.models import Order

from .decorators import owner_required


class OrderSearchForm(forms.Form):
    q = forms.CharField(
        label="Search orders",
        required=False,
        max_length=150,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Order number, customer name or email",
        }),
    )


PAYMENT_LABELS = dict(CheckoutDeliveryForm.base_fields["payment_method"].choices)
DELIVERY_LABELS = dict(CheckoutDeliveryForm.DELIVERY_CHOICES)
LOCKER_LABELS = dict(CheckoutDeliveryForm.base_fields["locker_location"].choices)
COUNTRY_LABELS = dict(CheckoutDeliveryForm.base_fields["country"].choices)


@owner_required
@require_GET
def order_list(request):
    filters = OrderSearchForm(request.GET)
    orders = Order.objects.select_related("user").order_by("-created_at", "-pk")
    filter_query = ""

    if filters.is_valid():
        term = filters.cleaned_data["q"]

        if term:
            matches = (
                Q(delivery_details__full_name__icontains=term)
                | Q(delivery_details__first_name__icontains=term)
                | Q(delivery_details__last_name__icontains=term)
                | Q(delivery_details__email__icontains=term)
            )
            order_number = term.removeprefix("#")
            if order_number.isascii() and order_number.isdecimal() and len(order_number) <= 18:
                matches |= Q(pk=int(order_number))

            orders = orders.filter(matches)
            filter_query = request.GET.copy()
            filter_query.pop("page", None)
            filter_query = filter_query.urlencode()
    else:
        orders = orders.none()

    page_obj = Paginator(orders, 20).get_page(request.GET.get("page"))
    for order in page_obj:
        order.payment_label = PAYMENT_LABELS.get(order.payment_method, "Not recorded")

    return render(request, "accounts/manage_orders.html", {
        "title": "Orders",
        "filters": filters,
        "page_obj": page_obj,
        "filter_query": filter_query,
        "list_query": request.GET.urlencode(),
    })


@owner_required
@require_GET
def order_detail(request, order_id):
    order = get_object_or_404(
        Order.objects.select_related("user").prefetch_related("items"),
        pk=order_id,
    )
    details = order.delivery_details or {}

    contact = [
        ("Name", details.get("full_name")),
        ("Email", details.get("email")),
        ("Phone", details.get("phone")),
        ("Company", details.get("company")),
        ("Tax ID", details.get("tax_id")),
    ]

    delivery_method = details.get("delivery_method")
    delivery = [("Method", DELIVERY_LABELS.get(delivery_method))]

    if delivery_method == "locker":
        locker = details.get("locker_location")
        delivery.append(("Pickup locker", LOCKER_LABELS.get(locker, locker)))
    else:
        country = details.get("country")
        delivery.extend([
            ("Street and number", details.get("shipping_address")),
            ("City", details.get("shipping_city")),
            ("Postal code", details.get("shipping_postal_code")),
            ("Region", details.get("region")),
            ("Country", COUNTRY_LABELS.get(country, country)),
        ])

    billing = []
    if details.get("different_billing_address"):
        country = details.get("billing_country")
        billing = [
            ("Name", details.get("billing_full_name")),
            ("Company", details.get("billing_company")),
            ("Tax ID", details.get("billing_tax_id")),
            ("Street and number", details.get("billing_address")),
            ("City", details.get("billing_city")),
            ("Postal code", details.get("billing_postal_code")),
            ("Region", details.get("billing_region")),
            ("Country", COUNTRY_LABELS.get(country, country)),
        ]

    return render(request, "accounts/manage_order_detail.html", {
        "order": order,
        "contact": [(label, value) for label, value in contact if value],
        "delivery": [(label, value) for label, value in delivery if value],
        "billing": [(label, value) for label, value in billing if value],
        "delivery_fee": details.get("delivery_fee"),
        "payment_label": PAYMENT_LABELS.get(order.payment_method, "Not recorded"),
        "list_query": request.GET.urlencode(),
    })