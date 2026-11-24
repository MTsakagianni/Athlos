from decimal import Decimal

from shop.models import Product


class Cart:
    SESSION_KEY = "shopping_cart"

    def __init__(self, request):
        self.session = request.session

        if self.SESSION_KEY not in self.session:
            self.session[self.SESSION_KEY] = {}

        self.items = self.session[self.SESSION_KEY]

    def add(self, product, quantity, variant=None):
        if not product.is_active:
            raise ValueError("This product is currently unavailable.")

        if not isinstance(quantity, int) or isinstance(quantity, bool):
            raise ValueError("Quantity must be a whole number.")

        if quantity < 1:
            raise ValueError("Quantity must be at least one.")

        if variant is not None:
            if variant.product_id != product.pk or not variant.is_active:
                raise ValueError("Please select a valid product option.")

            stock = variant.stock
            key = f"variant_{variant.pk}"
        else:
            if product.variants.exists():
                raise ValueError("Please select a product option.")

            stock = product.stock
            key = f"product_{product.pk}"

        existing_quantity = self.items.get(key, {}).get("quantity", 0)
        total_quantity = existing_quantity + quantity

        if total_quantity > 99:
            raise ValueError("You can add up to 99 units per item.")

        if total_quantity > stock:
            raise ValueError("The requested quantity is not available.")

        self.items[key] = {
            "product_id": product.pk,
            "variant_id": variant.pk if variant is not None else None,
            "quantity": total_quantity,
        }

        self.save()

    def remove(self, key):
        if key in self.items:
            del self.items[key]
            self.save()

    def clear(self):
        self.session.pop(self.SESSION_KEY, None)
        self.items = {}
        self.session.modified = True

    def save(self):
        self.session[self.SESSION_KEY] = self.items
        self.session.modified = True

    def __len__(self):
        return sum(
            item["quantity"]
            for item in self.items.values()
        )

    def get_rows(self):
        product_ids = [
            item["product_id"]
            for item in self.items.values()
        ]

        products = (
            Product.objects
            .filter(pk__in=product_ids, is_active=True)
            .prefetch_related("images", "variants")
        )

        products_by_id = {
            product.pk: product
            for product in products
        }

        rows = []

        for key, item in list(self.items.items()):
            product = products_by_id.get(item["product_id"])

            if product is None:
                self.remove(key)
                continue

            variants = list(product.variants.all())
            variant = None

            if item["variant_id"] is not None:
                variant = next(
                    (
                        option
                        for option in variants
                        if option.pk == item["variant_id"]
                        and option.is_active
                    ),
                    None,
                )

                if variant is None:
                    self.remove(key)
                    continue

            elif variants:
                self.remove(key)
                continue

            # A different variant's gallery photo must not become the fallback.
            image = next(
                (image for image in product.images.all() if image.variant_id is None),
                None,
            )
            image_url = image.image.url if image else ""
            image_alt = image.alt_text if image else product.name

            stock = product.stock

            if variant is not None:
                stock = variant.stock

                if variant.image:
                    image_url = variant.image.url
                    image_alt = (
                        variant.alt_text
                        or f"{product.name} — {variant.name}"
                    )

            quantity = item["quantity"]

            # Resolve prices from the database, never from submitted form values.
            unit_price = (
                variant.effective_price
                if variant is not None
                else product.price
            )

            rows.append({
                "key": key,
                "product": product,
                "variant": variant,
                "quantity": quantity,
                "unit_price": unit_price,
                "line_total": unit_price * quantity,
                "image_url": image_url,
                "image_alt": image_alt,
                "stock": stock,
                "is_available": quantity <= stock,
            })

        return rows

    def get_total(self, rows):
        return sum(
            (row["line_total"] for row in rows),
            Decimal("0.00"),
        )