from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from django.urls import reverse

from .models import Brand, Category, Product, ProductImage, ProductVariant


class ShopTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.brand = Brand.objects.create(name="ATHLOS", slug="athlos")
        cls.parent = Category.objects.create(name="Sports Nutrition", slug="sports-nutrition")
        cls.category = Category.objects.create(name="Protein", slug="protein", parent=cls.parent)
        cls.product = Product.objects.create(
            name="Whey", slug="whey", description="Protein powder", category=cls.category,
            brand=cls.brand, price=Decimal("39.90"), variant_type="flavour_weight",
        )
        cls.small = ProductVariant.objects.create(
            product=cls.product, name="Chocolate — 900 g", sku="WHEY-900", flavour="Chocolate",
            weight_grams=900, stock=10,
        )
        cls.large = ProductVariant.objects.create(
            product=cls.product, name="Chocolate — 2270 g", sku="WHEY-2270", flavour="Chocolate",
            weight_grams=2270, stock=5, price=Decimal("74.90"),
        )
        cls.shirt = Product.objects.create(
            name="Tank", slug="tank", description="Training tank", category=cls.category,
            brand=cls.brand, price=Decimal("24.90"), variant_type="size",
        )
        cls.size = ProductVariant.objects.create(product=cls.shirt, name="S", sku="TANK-S", stock=3)

    def save_favourites(self, keys):
        session = self.client.session
        session["favourite_items"] = keys
        session.save()

    def test_price_filter_does_not_match_two_different_variants(self):
        response = self.client.get(reverse("shop:product_list"), {"min_price": 45, "max_price": 65})
        self.assertEqual(list(response.context["products"]), [])

    def test_filtered_card_selects_matching_variant_and_price(self):
        response = self.client.get(reverse("shop:product_list"), {"min_price": 70})
        product = list(response.context["products"])[0]
        self.assertEqual(product.selected_variant.pk, self.large.pk)
        self.assertEqual(product.display_price, Decimal("74.90"))

    def test_parent_category_includes_child_products(self):
        response = self.client.get(reverse("shop:product_list"), {"category": self.parent.slug})
        self.assertEqual(response.context["product_count"], 2)

    def test_search_matches_brand(self):
        response = self.client.get(reverse("shop:product_list"), {"q": self.brand.name})
        self.assertEqual(response.context["product_count"], 2)

    def test_invalid_price_range_shows_validation_error(self):
        response = self.client.get(reverse("shop:product_list"), {"min_price": 80, "max_price": 10})
        self.assertTrue(response.context["filter_form"].errors)
        self.assertEqual(response.context["product_count"], 0)

    def test_legacy_size_and_product_favourites_merge(self):
        self.save_favourites([f"variant_{self.size.pk}", f"product_{self.shirt.pk}", "bad", None])
        response = self.client.get(reverse("shop:favourites"))
        self.assertEqual(len(response.context["rows"]), 1)
        self.assertTrue(response.context["rows"][0]["needs_size"])
        self.assertIsNone(response.context["rows"][0]["variant"])
        self.assertEqual(self.client.session["favourite_items"], [f"product_{self.shirt.pk}"])

    def test_toggling_size_removes_legacy_favourite(self):
        self.save_favourites([f"variant_{self.size.pk}"])
        response = self.client.post(reverse("shop:toggle_favourite", args=[self.shirt.pk]),
                                    {"variant_sku": self.size.sku},
                                    HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertFalse(response.json()["is_favourite"])
        self.assertTrue(response.json()["product_level"])
        self.assertEqual(self.client.session["favourite_items"], [])

    def test_different_package_favourites_remain_separate(self):
        self.save_favourites([f"variant_{self.small.pk}", f"variant_{self.large.pk}"])
        response = self.client.get(reverse("shop:favourites"))
        self.assertEqual(len(response.context["rows"]), 2)
        self.assertEqual({row["display_price"] for row in response.context["rows"]},
                         {Decimal("39.90"), Decimal("74.90")})

    def test_external_favourite_redirect_is_rejected(self):
        response = self.client.post(reverse("shop:toggle_favourite", args=[self.shirt.pk]),
                                    {"next": "https://example.org/"})
        self.assertRedirects(response, reverse("shop:product_list"))

    def test_favourites_require_post_and_csrf(self):
        url = reverse("shop:toggle_favourite", args=[self.shirt.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(Client(enforce_csrf_checks=True).post(url).status_code, 403)

    def test_continue_shopping_keeps_category_and_filters(self):
        params = {"category": self.parent.slug, "q": "Whey", "min_price": "30"}
        self.client.get(reverse("shop:product_list"), params)
        response = self.client.get(reverse("shop:favourites"))
        self.assertEqual(response.context["continue_shopping_url"],
                         "/shop/?category=sports-nutrition&q=Whey&min_price=30")
        response = self.client.get(reverse("shop:product_detail", args=[self.product.slug]))
        self.assertContains(response, ">Sports Nutrition</a>")
        self.assertEqual(response.context["continue_shopping_url"],
                         "/shop/?category=sports-nutrition&q=Whey&min_price=30")

    def test_invalid_filters_do_not_overwrite_return_destination(self):
        self.client.get(reverse("shop:product_list"), {"category": self.parent.slug})
        self.client.get(reverse("shop:product_list"), {"min_price": "invalid"})
        self.assertEqual(self.client.session["last_catalogue_url"], "/shop/?category=sports-nutrition")

    def test_return_destination_falls_back_to_shop(self):
        response = self.client.get(reverse("shop:favourites"))
        self.assertEqual(response.context["continue_shopping_url"], reverse("shop:product_list"))

    def test_inactive_and_wrong_product_variants_are_not_public(self):
        self.large.is_active = False
        self.large.save()
        url = reverse("shop:product_detail", args=[self.product.slug])
        for sku in [self.large.sku, self.size.sku]:
            self.assertEqual(self.client.get(url, {"variant": sku}).status_code, 404)

    def test_image_cannot_reference_another_products_variant(self):
        image = ProductImage(product=self.product, variant=self.size, alt_text="Wrong photo")
        with self.assertRaises(ValidationError):
            image.clean()

    def test_variant_price_falls_back_to_product_price(self):
        self.assertEqual(self.small.effective_price, self.product.price)
        self.assertEqual(self.large.effective_price, Decimal("74.90"))

    def test_catalogue_shows_availability_for_all_cards(self):
        response = self.client.get(reverse("shop:product_list"))
        self.assertContains(response, "data-card-stock", count=2)
        self.assertContains(response, "Choose a size")
        self.assertContains(response, "In stock")

    def test_only_selected_package_photos_are_in_gallery(self):
        self.small.image = "products/variants/small.webp"
        self.small.save()
        self.large.image = "products/variants/large.webp"
        self.large.save()
        ProductImage.objects.create(product=self.product, image="products/shared.webp", alt_text="Shared")
        response = self.client.get(reverse("shop:product_detail", args=[self.product.slug]),
                                   {"variant": self.large.sku})
        gallery = response.context["variant_galleries"][self.large.sku]
        self.assertEqual([photo["url"] for photo in gallery], [self.large.image.url])
