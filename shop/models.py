from uuid import uuid4

from django.db import IntegrityError, models, router, transaction
from django.utils.text import slugify
from django.core.exceptions import ValidationError
from django.conf import settings


class NamedSlugModel(models.Model):
    slug = models.SlugField(max_length=120, unique=True, blank=True, editable=False)

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if self.slug or kwargs.get("update_fields") is not None:
            return super().save(*args, **kwargs)

        database = kwargs.get("using") or router.db_for_write(type(self), instance=self)
        kwargs["using"] = database
        existing = type(self)._base_manager.using(database).exclude(pk=self.pk)
        base = slugify(self.name) or self._meta.model_name
        limit = self._meta.get_field("slug").max_length
        number = 1

        while True:
            suffix = "" if number == 1 else f"-{number}"
            candidate = f"{base[:limit - len(suffix)]}{suffix}"
            if not existing.filter(slug=candidate).exists():
                self.slug = candidate
                try:
                    # Roll back only this write if another request reserves the slug.
                    with transaction.atomic(using=database):
                        return super().save(*args, **kwargs)
                except IntegrityError:
                    self.slug = ""
                    if not existing.filter(slug=candidate).exists():
                        raise
            number += 1


class Category(NamedSlugModel):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)

    parent = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        related_name="subcategories",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class Brand(NamedSlugModel):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class VariantType(NamedSlugModel):
    class BuiltIn(models.TextChoices):
        COLOUR = "colour", "Colour"
        SIZE = "size", "Size"
        FLAVOUR = "flavour", "Flavour"
        FLAVOUR_WEIGHT = "flavour_weight", "Flavour and weight"
        PACK_SIZE = "pack_size", "Pack size"

    name = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ["name", "pk"]

    @property
    def is_built_in(self):
        return self.slug in self.BuiltIn.values

    def __str__(self):
        return self.name


class Product(NamedSlugModel):
    VariantType = VariantType.BuiltIn

    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True, editable=False)
    sku = models.CharField("SKU", max_length=50, unique=True, blank=True, null=True)
    description = models.TextField()

    # The option type determines which selection controls the shop displays.
    variant_type = models.ForeignKey(
        "VariantType",
        to_field="slug",
        db_column="variant_type",
        on_delete=models.PROTECT,
        related_name="products",
        default=VariantType.COLOUR,
    )

    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="products",
    )

    brand = models.ForeignKey(
        Brand,
        on_delete=models.PROTECT,
        related_name="products",
    )

    price = models.DecimalField(max_digits=10, decimal_places=2)
    stock = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(price__gt=0),
                name="shop_product_price_positive",
            ),
        ]

    def save(self, *args, **kwargs):
        if self.sku or kwargs.get("update_fields") is not None:
            return super().save(*args, **kwargs)

        database = kwargs.get("using") or router.db_for_write(type(self), instance=self)
        kwargs["using"] = database
        existing = type(self)._base_manager.using(database).exclude(pk=self.pk)
        base = (slugify(self.name).replace("_", "-") or "product")
        limit = self._meta.get_field("sku").max_length
        number = 1
        original_slug = self.slug

        while True:
            suffix = "" if number == 1 else f"-{number}"
            candidate = f"{base[:limit - len(suffix)]}{suffix}"
            if not existing.filter(sku__iexact=candidate).exists():
                self.sku = candidate
                try:
                    with transaction.atomic(using=database):
                        return super().save(*args, **kwargs)
                except IntegrityError:
                    self.sku = None
                    self.slug = original_slug
                    if not existing.filter(sku__iexact=candidate).exists():
                        raise
            number += 1

    def get_variant_type_display(self):
        return self.variant_type.name

    def clean(self):
        super().clean()
        if self.pk and self.variant_type_id == self.VariantType.FLAVOUR_WEIGHT:
            incomplete = self.variants.filter(
                models.Q(flavour="") | models.Q(weight_grams__isnull=True)
            )
            if incomplete.exists():
                raise ValidationError({
                    "variant_type": "Enter flavour and weight on all existing variants first.",
                })

    def __str__(self):
        return self.name

class ProductImage(models.Model):
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="images",
    )

    # An empty variant makes the image available to the whole product.
    variant = models.ForeignKey(
        "ProductVariant",
        on_delete=models.CASCADE,
        related_name="gallery_images",
        blank=True,
        null=True,
    )

    image = models.ImageField(upload_to="products/")
    alt_text = models.CharField(max_length=200)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]

    def clean(self):
        super().clean()

        # Prevent attaching another product's variant to this image.
        if (
            self.variant_id
            and self.product_id
            and self.variant.product_id != self.product_id
        ):
            

            raise ValidationError({
                "variant": "Choose a variant belonging to this product.",
            })

    def __str__(self):
        return f"{self.product.name} — image {self.position}"

class ProductVariant(models.Model):
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="variants",
    )

    name = models.CharField(max_length=100)
    sku = models.CharField(max_length=50, unique=True)
    stock = models.PositiveIntegerField(default=0)

    flavour = models.CharField(max_length=100, blank=True)

    weight_grams = models.PositiveIntegerField(
        blank=True,
        null=True,
    )

    # An empty price inherits the product price for existing colour and size options.
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        blank=True,
        null=True,
    )

    image = models.ImageField(
        upload_to="products/variants/",
        blank=True,
    )

    alt_text = models.CharField(max_length=200, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["product", "name"],
                name="shop_unique_product_variant_name",
            ),
            models.UniqueConstraint(
                fields=["product", "flavour", "weight_grams"],
                condition=(
                    ~models.Q(flavour="")
                    & models.Q(weight_grams__isnull=False)
                ),
                name="shop_unique_flavour_weight",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(price__isnull=True)
                    | models.Q(price__gt=0)
                ),
                name="shop_variant_price_positive",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(weight_grams__isnull=True)
                    | models.Q(weight_grams__gt=0)
                ),
                name="shop_variant_weight_positive",
            ),
        ]

    @property
    def effective_price(self):
        """Resolve the selling price in one place for all variant types."""
        return self.price if self.price is not None else self.product.price

    def clean(self):
        super().clean()

        if not self.product_id:
            return

        if self.product.variant_type_id != Product.VariantType.FLAVOUR_WEIGHT:
            return

        errors = {}

        # Both values identify the exact combination purchased by the customer.
        if not self.flavour.strip():
            errors["flavour"] = "Enter a flavour for this combination."

        if not self.weight_grams:
            errors["weight_grams"] = "Enter the package weight in grams."

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.product.name} — {self.name}"

class Favourite(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="favourites",
    )

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="favourites",
    )

    variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.CASCADE,
        related_name="favourites",
        blank=True,
        null=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "product"],
                condition=models.Q(variant__isnull=True),
                name="shop_unique_user_favourite_product",
            ),
            models.UniqueConstraint(
                fields=["user", "variant"],
                condition=models.Q(variant__isnull=False),
                name="shop_unique_user_favourite_variant",
            ),
        ]

    def clean(self):
        super().clean()

        if self.variant_id and self.product_id:
            if self.variant.product_id != self.product_id:
                raise ValidationError({
                    "variant": "Choose a variant belonging to this product.",
                })

            if self.product.variant_type_id == Product.VariantType.SIZE:
                raise ValidationError({
                    "variant": "Save this product without a specific size.",
                })

    def __str__(self):
        return f"{self.user} — {self.product}" 

class CategoryView(models.Model):
    category = models.ForeignKey(
        Category,
        on_delete=models.CASCADE,
        related_name="view_events",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    def __str__(self):
        return self.category.name       

class ProductView(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
    )
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    viewed_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "product"],
                name="shop_unique_user_product_view",
            ),
        ]

class ProductReview(models.Model):
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="product_reviews",
    )
    rating = models.PositiveSmallIntegerField()
    body = models.CharField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["product", "user"],
                name="one_review_per_product_user",
            ),
            models.CheckConstraint(
                condition=models.Q(rating__gte=1, rating__lte=5),
                name="product_review_rating_between_1_and_5",
            ),
        ]

class UploadedProductImage(models.Model):
    """Store image bytes independently of Render's temporary filesystem."""

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    content = models.BinaryField()
    content_type = models.CharField(max_length=32)
