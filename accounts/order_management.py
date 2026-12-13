from django import forms
from django.core.paginator import Paginator
from django.db.models import Prefetch, Q
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET

from cart.forms import CheckoutDeliveryForm
from cart.models import Order, OrderItem

from .decorators import role_required
from .roles import can_manage_users, can_view_orders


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

    sort = forms.ChoiceField(
        label="Sort by",
        choices=[("newest", "Newest first"), ("oldest", "Oldest first")],
        initial="newest",
        required=False,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    start = forms.DateField(
        label="From",
        required=False,
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date", "class": "form-control"}),
    )
    end = forms.DateField(
        label="To",
        required=False,
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date", "class": "form-control"}),
    )

    def clean(self):
        filters = super().clean()
        start = filters.get("start")
        end = filters.get("end")
        if start and end and start > end:
            self.add_error("end", "Choose a date on or after the start date.")
        return filters


PAYMENT_LABELS = dict(CheckoutDeliveryForm.base_fields["payment_method"].choices)
DELIVERY_LABELS = dict(CheckoutDeliveryForm.DELIVERY_CHOICES)
LOCKER_LABELS = dict(CheckoutDeliveryForm.base_fields["locker_location"].choices)
COUNTRY_LABELS = dict(CheckoutDeliveryForm.base_fields["country"].choices)


@role_required(can_view_orders)
@require_GET
def order_list(request):
    show_customer_details = can_manage_users(request.user)
    filters = OrderSearchForm(request.GET)
    orders = Order.objects.all()
    if show_customer_details:
        orders = orders.select_related("user")
    else:
        orders = orders.only("pk", "created_at")
        filters.fields["q"].widget.attrs["placeholder"] = "Order number"
    filter_query = ""

    if filters.is_valid():
        term = filters.cleaned_data["q"]

        if term:
            order_number = term.removeprefix("#")
            matches = Q(pk__in=[])
            if order_number.isascii() and order_number.isdecimal() and len(order_number) <= 18:
                matches = Q(pk=int(order_number))

            if show_customer_details:
                matches |= (
                    Q(delivery_details__full_name__icontains=term)
                    | Q(delivery_details__first_name__icontains=term)
                    | Q(delivery_details__last_name__icontains=term)
                    | Q(delivery_details__email__icontains=term)
                )

            orders = orders.filter(matches)

        # Match the dates shown in the site's timezone before paginating.
        if filters.cleaned_data["start"]:
            orders = orders.filter(created_at__date__gte=filters.cleaned_data["start"])
        if filters.cleaned_data["end"]:
            orders = orders.filter(created_at__date__lte=filters.cleaned_data["end"])

        if filters.cleaned_data["sort"] == "oldest":
            orders = orders.order_by("created_at", "pk")
        else:
            orders = orders.order_by("-created_at", "-pk")

        # Keep sorting and date filters even when the search field is empty.
        query = request.GET.copy()
        query.pop("page", None)
        filter_query = query.urlencode()
    else:
        orders = orders.none()

    page_obj = Paginator(orders, 20).get_page(request.GET.get("page"))
    if show_customer_details:
        for order in page_obj:
            order.payment_label = PAYMENT_LABELS.get(order.payment_method, "Not recorded")

    return render(request, "accounts/manage_orders.html", {
        "title": "Orders",
        "show_customer_details": show_customer_details,
        "filters": filters,
        "page_obj": page_obj,
        "filter_query": filter_query,
        "list_query": request.GET.urlencode(),
    })


@role_required(can_view_orders)
@require_GET
def order_detail(request, order_id):
    # Catalogue staff need line items, but customer and payment data stay owner-only.
    if not can_manage_users(request.user):
        items = OrderItem.objects.only(
            "order", "product_name", "variant_name", "sku", "quantity",
        )
        order = get_object_or_404(
            Order.objects.only("pk", "created_at").prefetch_related(
                Prefetch("items", queryset=items),
            ),
            pk=order_id,
        )
        return render(request, "accounts/manage_order_detail.html", {
            "order": order,
            "show_customer_details": False,
            "list_query": request.GET.urlencode(),
        })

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
        "show_customer_details": True,
        "contact": [(label, value) for label, value in contact if value],
        "delivery": [(label, value) for label, value in delivery if value],
        "billing": [(label, value) for label, value in billing if value],
        "delivery_fee": details.get("delivery_fee"),
        "payment_label": PAYMENT_LABELS.get(order.payment_method, "Not recorded"),
        "list_query": request.GET.urlencode(),
    })
