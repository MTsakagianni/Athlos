from django.contrib import admin

from .models import Brand, Category, Product, ProductImage, ProductVariant, VariantType


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "parent"]
    list_filter = ["parent"]
    search_fields = ["name"]
    readonly_fields = ["slug"]


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    search_fields = ["name"]
    readonly_fields = ["slug"]


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    fields = ["image", "alt_text", "variant", "position"]
    extra = 1

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "variant":
            product_id = request.resolver_match.kwargs.get("object_id")

            # Only saved variants of the current product are valid choices.
            kwargs["queryset"] = ProductVariant.objects.filter(
                product_id=product_id,
            )

        return super().formfield_for_foreignkey(
            db_field,
            request,
            **kwargs,
        )


class ProductVariantInline(admin.StackedInline):
    model = ProductVariant
    extra = 0

    fieldsets = [
        (None, {
            "fields": [
                "name",
                "sku",
                ("stock", "price"),
                "is_active",
            ],
            "description": (
                "Leave price empty to use the product price."
            ),
        }),
        ("Flavour and weight", {
            "fields": [
                ("flavour", "weight_grams"),
            ],
            "description": (
                "For flavour-and-weight products, enter both values. "
                "Use whole grams, for example 900 for 900 g."
            ),
        }),
        ("Photo", {
            "fields": [
                "image",
                "alt_text",
            ],
        }),
    ]


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["name", "brand", "category", "price", "stock", "is_active"]
    list_filter = ["is_active", "category", "brand"]
    search_fields = ["name", "description", "brand__name"]
    readonly_fields = ["slug"]
    inlines = [ProductImageInline, ProductVariantInline]


@admin.register(VariantType)
class VariantTypeAdmin(admin.ModelAdmin):
    list_display = ["name", "slug"]
    search_fields = ["name", "slug"]
    readonly_fields = ["slug"]
