"""Filter administration querysets before taking a page of results."""

from django import forms
from django.core.paginator import Paginator
from django.db.models import Case, Min, Q, Value, When
from django.urls import reverse
from django.shortcuts import render

from shop.models import Brand, Category, VariantType

from .roles import COACH_AND_CATALOGUE


def choice(label, choices):
    return forms.ChoiceField(
        label=label,
        required=False,
        choices=[("", "All"), *choices],
        widget=forms.Select(attrs={"class": "form-select"}),
    )


def related_choice(label, model):
    return forms.ModelChoiceField(
        label=label,
        queryset=model.objects.all(),
        required=False,
        empty_label="All",
        widget=forms.Select(attrs={"class": "form-select"}),
    )


class TableFilters(forms.Form):
    q = forms.CharField(
        label="Search",
        required=False,
        max_length=200,
        widget=forms.SearchInput(attrs={"class": "form-control", "autocomplete": "off"}),
    )

    def apply(self, queryset, search_fields):
        self.is_valid()
        term = self.cleaned_data.get("q")
        if term:
            for word in term.split():
                matches = Q()
                for field in search_fields:
                    matches |= Q(**{f"{field}__icontains": word})
                queryset = queryset.filter(matches).distinct()

            exact = Q()
            prefix = Q()
            for field in search_fields:
                exact |= Q(**{f"{field}__iexact": term})
                prefix |= Q(**{f"{field}__istartswith": term})
            ordering = queryset.query.order_by or queryset.model._meta.ordering
            rank = Case(When(exact, then=Value(0)), When(prefix, then=Value(1)), default=Value(2))
            if "variants__sku" in search_fields:
                rank = Min(rank)
            queryset = queryset.alias(search_rank=rank).order_by("search_rank", *ordering)
        return self.filter_options(queryset)

    def filter_options(self, queryset):
        return queryset

class StatusFilters(TableFilters):
    status = choice("Status", [("active", "Active"), ("inactive", "Inactive")])

    def filter_options(self, queryset):
        status = self.cleaned_data.get("status")
        if status:
            queryset = queryset.filter(is_active=status == "active")
        return queryset


class ProductFilters(StatusFilters):
    category = related_choice("Category", Category)
    brand = related_choice("Brand", Brand)

    def filter_options(self, queryset):
        queryset = super().filter_options(queryset)
        category = self.cleaned_data.get("category")
        if category:
            # CategoryForm limits the catalogue to a parent and one subcategory level.
            queryset = queryset.filter(Q(category=category) | Q(category__parent=category))
        brand = self.cleaned_data.get("brand")
        if brand:
            queryset = queryset.filter(brand=brand)
        return queryset


class CategoryFilters(TableFilters):
    parent = forms.ModelChoiceField(
        label="Parent category",
        queryset=Category.objects.filter(parent__isnull=True),
        required=False,
        empty_label="All",
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    def filter_options(self, queryset):
        parent = self.cleaned_data.get("parent")
        if parent:
            queryset = queryset.filter(parent=parent)
        return queryset


class BrandFilters(TableFilters):
    brand = related_choice("Brand", Brand)

    def filter_options(self, queryset):
        brand = self.cleaned_data.get("brand")
        return queryset.filter(pk=brand.pk) if brand else queryset


class VariantTypeFilters(TableFilters):
    origin = choice("Type", [("built-in", "Built-in"), ("custom", "Custom")])

    def filter_options(self, queryset):
        origin = self.cleaned_data.get("origin")
        if origin == "built-in":
            return queryset.filter(slug__in=VariantType.BuiltIn.values)
        if origin == "custom":
            return queryset.exclude(slug__in=VariantType.BuiltIn.values)
        return queryset


class UserFilters(StatusFilters):
    role = choice("Role", [
        ("Owner", "Owner"),
        ("Catalogue Manager", "Catalogue Manager"),
        ("Coach", "Coach"),
        (COACH_AND_CATALOGUE, COACH_AND_CATALOGUE),
        ("User", "Customer"),
        ("Developer", "Developer"),
    ])

    def filter_options(self, queryset):
        queryset = super().filter_options(queryset)
        role = self.cleaned_data.get("role")

        if not role:
            return queryset

        developer = Q(is_superuser=True) | Q(is_staff=True)
        if role == "Developer":
            return queryset.filter(developer)

        queryset = queryset.exclude(developer)
        if role == "Owner":
            return queryset.filter(groups__name="Owner")

        queryset = queryset.exclude(groups__name="Owner")

        if role == COACH_AND_CATALOGUE:
            return queryset.filter(groups__name="Coach").filter(
                groups__name="Catalogue Manager"
            )

        if role == "Coach":
            return queryset.filter(groups__name="Coach").exclude(
                groups__name="Catalogue Manager"
            )

        if role == "Catalogue Manager":
            return queryset.filter(groups__name="Catalogue Manager").exclude(
                groups__name="Coach"
            )

        return queryset.exclude(groups__name__in=["Coach", "Catalogue Manager"])
def table_context(request, queryset, form_class, search_fields, search_label):
    filters = form_class(request.GET)
    filters.fields["q"].label = search_label
    filtered = filters.apply(queryset, search_fields)
    page_obj = Paginator(filtered, 12).get_page(request.GET.get("page"))
    params = request.GET.copy()
    for key in list(params):
        if key not in filters.fields or not params.get(key):
            params.pop(key)
    return {
        "filters": filters,
        "page_obj": page_obj,
        "filter_query": params.urlencode(),
    }


def render_table(request, template, queryset, form_class, search_fields, title, search_label, add=None):
    context = table_context(request, queryset, form_class, search_fields, search_label)
    context["title"] = title
    if add:
        context["add_url"], context["add_label"] = add
    return render(request, f"accounts/{template}.html", context)


def render_editor(request, template, title, return_url="", back_label="", uploads=False, **context):
    return render(request, f"accounts/{template}.html", {
        "title": title,
        "return_url": return_url,
        "back_label": back_label,
        "uploads": uploads,
        **context,
    })


def product_list_url(request):
    params = request.GET.copy()
    for key in list(params):
        if key not in {"q", "status", "category", "brand", "page"}:
            params.pop(key)
    query = params.urlencode()
    url = reverse("accounts:manage_products")
    return f"{url}?{query}" if query else url
