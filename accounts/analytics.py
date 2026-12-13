from datetime import timedelta
from django import forms
from django.contrib.auth import get_user_model

from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncDate
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET

from cart.models import Order, OrderItem

from .decorators import role_required
from .roles import can_view_analytics

from shop.models import Category, CategoryView, Product
from django.urls import reverse

class AnalyticsDateForm(forms.Form):
    start = forms.DateField(
        label="From",
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(
            format="%Y-%m-%d",
            attrs={"type": "date", "class": "form-control"},
        ),
    )
    end = forms.DateField(
        label="To",
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(
            format="%Y-%m-%d",
            attrs={"type": "date", "class": "form-control"},
        ),
    )

    category = forms.ModelChoiceField(
        label="Category",
        queryset=Category.objects.select_related("parent").order_by("name"),
        required=False,
        empty_label="All categories",
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    def clean(self):
        dates = super().clean()
        start = dates.get("start")
        end = dates.get("end")

        if start and end:
            days = (end - start).days

            if days < 0:
                self.add_error("end", "Choose an end date on or after the start date.")
            elif days >= 366:
                self.add_error("end", "Choose a period of up to 366 days.")

        return dates


def default_dates():
    end = timezone.localdate()
    return {"start": end - timedelta(days=29), "end": end}

@role_required(can_view_analytics)
@require_GET
def dashboard(request):
    filters = AnalyticsDateForm(initial=default_dates())
    return render(request, "accounts/analytics.html", {"filters": filters})


@role_required(can_view_analytics, redirect_denied_page=False)
@require_GET
def dashboard_data(request):
    filters = AnalyticsDateForm(request.GET or default_dates())
    if not filters.is_valid():
        return JsonResponse({"errors": filters.errors.get_json_data()}, status=400)

    start = filters.cleaned_data["start"]
    end = filters.cleaned_data["end"]
    category = filters.cleaned_data["category"]

    orders = Order.objects.filter(created_at__date__range=(start, end))
    items = OrderItem.objects.filter(order__in=orders)

    if category is None:
        daily_sales = (
            orders.annotate(day=TruncDate("created_at"))
            .values("day")
            .annotate(orders=Count("pk"), revenue=Sum("total"))
            .order_by("day")
        )
    else:
        selected_categories = Q(category=category) | Q(category__parent=category)
        items = items.filter(selected_categories)

        daily_sales = (
            items.annotate(day=TruncDate("order__created_at"))
            .values("day")
            .annotate(
                orders=Count("order_id", distinct=True),
                revenue=Sum(F("quantity") * F("unit_price")),
            )
            .order_by("day")
        )
    if category is None:
        totals = orders.aggregate(
            orders=Count("pk"),
            revenue=Sum("total", default=0),
        )
    else:
        totals = items.aggregate(
            orders=Count("order_id", distinct=True),
            revenue=Sum(F("quantity") * F("unit_price"), default=0),
        )

    best_sellers = (
        items.filter(product__isnull=False)
        .values("product_id", "product__name")
        .annotate(units=Sum("quantity"))
        .order_by("-units", "product__name", "product_id")[:5]
    )

    products = Product.objects.filter(is_active=True)

    if category is not None:
        products = products.filter(
            Q(category=category) | Q(category__parent=category)
        )

    sold_product_ids = (
        items.filter(product__isnull=False)
        .order_by()
        .values("product_id")
    )

    unsold_products = (
        products.exclude(pk__in=sold_product_ids)
        .order_by("name", "pk")
        .values("pk", "name")
    )

    daily_registrations = (
        get_user_model().objects
        .filter(date_joined__date__range=(start, end))
        .annotate(day=TruncDate("date_joined"))
        .values("day")
        .annotate(registrations=Count("pk"))
        .order_by("day")
    )

    # Use the same category tree for views and sales under the selected filter.
    category_views = CategoryView.objects.filter(
        created_at__date__range=(start, end),
    )

    if category is not None:
        category_views = category_views.filter(selected_categories)

    most_viewed_categories = (
        category_views
        .values("category_id", "category__name")
        .annotate(views=Count("pk"))
        .order_by("-views", "category__name", "category_id")[:5]
    )

    return JsonResponse({
        "daily_sales": list(daily_sales),
        "totals": totals,
        "best_sellers": list(best_sellers),
        "unsold_products": [
            {
                "name": product["name"],
                "url": reverse(
                    "accounts:edit_product",
                    kwargs={"product_id": product["pk"]},
                ),
            }
            for product in unsold_products
        ],
        "daily_registrations": list(daily_registrations),
        "most_viewed_categories": list(most_viewed_categories),
    })
