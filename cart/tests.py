from decimal import Decimal

from django.test import Client, TestCase, override_settings
from django.urls import reverse

from shop.models import Brand, Category, Product, ProductVariant


class CartTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        brand = Brand.objects.create(name="ATHLOS", slug="athlos")
        category = Category.objects.create(name="Essentials", slug="essentials")
        cls.product = Product.objects.create(
            name="Tank", slug="tank", description="Training tank", category=category,
            brand=brand, price=Decimal("24.90"), variant_type_id="size",
        )
        cls.variant = ProductVariant.objects.create(
            product=cls.product, name="S", sku="TANK-S", stock=5, price=Decimal("29.90"),
        )

    def add_item(self, quantity=1, **extra):
        return self.client.post(reverse("cart:add", args=[self.product.pk]),
                                {"quantity": quantity, "variant_sku": self.variant.sku, **extra},
                                HTTP_X_REQUESTED_WITH="XMLHttpRequest")

    def test_empty_cart_renders_without_undo(self):
        response = self.client.get(reverse("cart:detail"))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["can_undo"])
        self.assertContains(response, "Your cart is empty")

    def test_removing_last_item_keeps_label_and_undo(self):
        self.add_item()
        response = self.client.post(reverse("cart:remove", args=[f"variant_{self.variant.pk}"]), follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["can_undo"])
        self.assertContains(response, "Tank — S")
        self.assertEqual(response.context["rows"], [])
        response = self.client.post(reverse("cart:undo"), follow=True)
        self.assertEqual(response.context["rows"][0]["quantity"], 1)
        self.assertFalse(response.context["can_undo"])

    def test_price_is_read_from_database_not_posted_value(self):
        self.add_item(2, price="0.01")
        response = self.client.get(reverse("cart:detail"))
        self.assertEqual(response.context["cart_total"], Decimal("59.80"))

    def test_cumulative_quantity_cannot_exceed_stock(self):
        self.assertTrue(self.add_item(4).json()["ok"])
        response = self.add_item(2)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.session["shopping_cart"][f"variant_{self.variant.pk}"]["quantity"], 4)

    def test_cart_requires_variant_for_variant_product(self):
        response = self.client.post(reverse("cart:add", args=[self.product.pk]), {"quantity": 1},
                                    HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["ok"])

    def test_invalid_quantity_is_rejected(self):
        for quantity in [0, -1, "1.5", 100, "bad"]:
            self.assertEqual(self.add_item(quantity).status_code, 400)

    def test_quantity_update_rechecks_stock(self):
        self.add_item()
        response = self.client.post(reverse("cart:update", args=[f"variant_{self.variant.pk}"]),
                                    {"quantity": 6}, follow=True)
        self.assertEqual(response.context["rows"][0]["quantity"], 1)
        self.assertContains(response, "Only 5 units")

    def test_size_cart_heart_uses_product_favourite(self):
        self.add_item()
        session = self.client.session
        session["favourite_items"] = [f"variant_{self.variant.pk}"]
        session.save()
        response = self.client.get(reverse("cart:detail"))
        self.assertTrue(response.context["rows"][0]["is_favourite"])
        self.assertEqual(self.client.session["favourite_items"], [f"product_{self.product.pk}"])

    def test_undo_rechecks_current_stock(self):
        self.add_item(3)
        self.client.post(reverse("cart:remove", args=[f"variant_{self.variant.pk}"]))
        self.variant.stock = 1
        self.variant.save()
        response = self.client.post(reverse("cart:undo"), follow=True)
        self.assertEqual(response.context["rows"], [])
        self.assertContains(response, "requested quantity is not available")

    def test_deactivated_item_is_removed_from_cart(self):
        self.add_item()
        self.variant.is_active = False
        self.variant.save()
        response = self.client.get(reverse("cart:detail"))
        self.assertEqual(response.context["rows"], [])
        self.assertEqual(self.client.session["shopping_cart"], {})

    def test_mutations_require_post_and_csrf(self):
        key = f"variant_{self.variant.pk}"
        urls = [reverse("cart:add", args=[self.product.pk]), reverse("cart:update", args=[key]),
                reverse("cart:remove", args=[key]), reverse("cart:undo")]
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 405)
            self.assertEqual(Client(enforce_csrf_checks=True).post(url).status_code, 403)

    def test_plain_post_returns_to_the_filtered_catalogue(self):
        self.client.get(reverse("shop:product_list"), {"q": "Tank"})
        response = self.client.post(reverse("cart:add", args=[self.product.pk]), {
            "quantity": 1, "variant_sku": self.variant.sku, "return_to": "shop",
        })
        self.assertRedirects(response, "/shop/?q=Tank")

    def test_another_products_variant_cannot_be_added(self):
        other = Product.objects.create(
            name="Other", slug="other", description="Other", category=self.product.category,
            brand=self.product.brand, price=Decimal("10"), stock=5,
        )
        response = self.client.post(reverse("cart:add", args=[other.pk]), {
            "quantity": 1, "variant_sku": self.variant.sku,
        }, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.session["shopping_cart"], {})


    @override_settings(DEBUG=False)
    def test_guest_checkout_login_renders_without_password_reset_route(self):
        self.add_item()
        checkout_url = reverse("cart:checkout")

        response = self.client.get(checkout_url, {"account": "login"})
        self.assertContains(response, "Log in and continue")
        self.assertNotContains(response, "Forgot password?")

        response = self.client.post(checkout_url, {
            "account_action": "login",
            "username": "nonexistent-user",
            "password": "invalid-password",
        })
        self.assertContains(response, "Log in and continue")
        self.assertNotContains(response, "Forgot password?")
        self.assertTrue(response.context["account_form"].non_field_errors())
        self.assertFalse(response.wsgi_request.user.is_authenticated)
