from io import BytesIO
from tempfile import TemporaryDirectory

from django.contrib.auth.models import Group, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from shop.models import Brand, Category, CategoryView, Product, ProductVariant, VariantType

class AdministrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user(username="catalogue-admin")
        cls.admin.groups.add(Group.objects.get(name="Owner"))

        cls.manager = User.objects.create_user(username="catalogue-manager")
        cls.manager.groups.add(Group.objects.get(name="Catalogue Manager"))
        cls.coach = User.objects.create_user(username="coach")
        cls.coach.groups.add(Group.objects.get(name="Coach"), Group.objects.get(name="User"))
        cls.user = User.objects.create_user(username="customer")
        cls.user.groups.add(Group.objects.get(name="User"))
        cls.parent = Category.objects.create(name="Equipment")
        cls.child = Category.objects.create(name="Pull-up bars", parent=cls.parent)
        cls.other = Category.objects.create(name="Nutrition")
        cls.brand = Brand.objects.create(name="ATHLOS")
        cls.product = Product.objects.create(
            name="Doorway Bar", category=cls.child, brand=cls.brand,
            price=25, stock=5, description="Training equipment.",
        )

    def setUp(self):
        self.client.force_login(self.admin)

    def test_new_type_is_available_on_add_and_edit_and_options_are_per_product(self):
        add_type = reverse("accounts:add_variant_type")
        response = self.client.post(add_type, {"name": "Material"})
        self.assertRedirects(response, reverse("accounts:manage_variant_types"))
        material = VariantType.objects.get(slug="material")
        add_product = reverse("accounts:add_product")
        edit_product = reverse("accounts:edit_product", args=[self.product.pk])
        for url in (add_product, edit_product):
            self.assertContains(self.client.get(url), '<option value="material">Material</option>')

        product_fields = {
            "name": "Parallettes", "description": "Training equipment.",
            "category": self.child.pk, "brand": self.brand.pk, "price": "25.00",
            "stock": 5, "variant_type": material.slug, "is_active": "on",
        }
        image_buffer = BytesIO()
        Image.new("RGB", (8, 8)).save(image_buffer, "PNG")
        with TemporaryDirectory() as media_root, self.settings(MEDIA_ROOT=media_root):
            response = self.client.post(add_product, {
                **product_fields, "image": SimpleUploadedFile("bars.png", image_buffer.getvalue()),
                "alt_text": "Parallettes",
            })
            self.assertRedirects(response, reverse("accounts:manage_products"))
        new_product = Product.objects.get(slug="parallettes")
        self.assertEqual(new_product.variant_type, material)

        product_fields["name"] = "Renamed Doorway Bar"
        response = self.client.post(edit_product, product_fields)
        self.assertRedirects(response, reverse("accounts:manage_products"))
        self.product.refresh_from_db()
        self.assertEqual(self.product.variant_type, material)
        self.assertEqual(self.product.slug, "doorway-bar")

        add_option = reverse("accounts:add_product_variant", args=[self.product.pk])
        for name in ("Wood", "Steel"):
            response = self.client.post(add_option, {
                "name": name, "sku": f"BAR-{name}", "stock": "3", "is_active": "on",
            })
            self.assertRedirects(response, edit_product)
        wood = self.product.variants.get(name="Wood")
        edit_option = reverse("accounts:edit_product_variant", args=[self.product.pk, wood.pk])
        self.assertContains(self.client.get(edit_option), "Edit Variant")
        self.assertRedirects(self.client.post(edit_option, {
            "name": "Wood", "sku": wood.sku, "stock": 4, "is_active": "on",
        }), edit_product)
        wood.refresh_from_db()
        self.assertEqual(wood.stock, 4)
        self.assertEqual(new_product.variants.count(), 0)
        self.assertContains(
            self.client.get(reverse("shop:product_detail", args=[self.product.slug])),
            "Material",
        )

    def test_flavour_and_weight_validate_required_and_duplicate_combinations(self):
        self.product.variant_type_id = Product.VariantType.FLAVOUR_WEIGHT
        self.product.save(update_fields=["variant_type"])
        url = reverse("accounts:add_product_variant", args=[self.product.pk])
        variant_data = {"name": "Chocolate", "sku": "CHOC-900", "stock": 3}
        response = self.client.post(url, variant_data)
        self.assertContains(response, "Enter a flavour for this combination.")
        self.assertContains(response, "Enter the package weight in grams.")
        response = self.client.post(url, {
            **variant_data, "flavour": "Chocolate", "weight_grams": 900,
        })
        self.assertEqual(response.status_code, 302)
        response = self.client.post(url, {
            **variant_data, "sku": "CHOC-900-2", "flavour": "Chocolate", "weight_grams": 900,
        })
        self.assertContains(response, "already has a variant with that name")
        self.assertContains(response, "already has a variant with that flavour and weight")

    def test_parent_filter_matches_before_pagination_and_retains_params(self):
        for number in range(13):
            Product.objects.create(
                name=f"Bar {number:02}", category=self.child if number else self.parent,
                brand=self.brand, price=25,
            )
        Product.objects.create(name="Bar Unrelated", category=self.other, brand=self.brand, price=25)
        url = reverse("accounts:manage_products")
        filters = {"q": "Bar", "category": self.parent.pk, "status": "active"}
        response = self.client.get(url, filters)
        self.assertContains(response, "14 results")
        self.assertContains(response, f"q=Bar&amp;category={self.parent.pk}&amp;status=active&amp;page=2")
        self.assertContains(response, f'href="{url}">Clear filters')
        response = self.client.get(url, {**filters, "page": "2"})
        self.assertEqual(len(response.context["page_obj"]), 2)
        self.assertNotContains(response, "Bar Unrelated")
        self.assertContains(response, "Doorway Bar")

    def test_all_other_tables_search_and_filter(self):
        VariantType.objects.create(name="Material")
        ProductVariant.objects.create(product=self.product, name="Black", sku="BAR-BLK")
        cases = [
            ("categories", {"q": "bars", "parent": self.parent.pk}, "Pull-up bars"),
            ("brands", {"q": "ath"}, "ATHLOS"),
            ("variant_types", {"q": "material"}, "Material"),
            ("users", {"q": "customer", "role": "User", "status": "active"}, "customer"),
        ]
        for table, filters, row in cases:
            with self.subTest(table=table):
                response = self.client.get(reverse(f"accounts:manage_{table}"), filters)
                self.assertContains(response, "1 result")
                self.assertContains(response, row)
                self.assertEqual(response.context["page_obj"].paginator.count, 1)

    def test_slug_collisions_and_renames_for_every_model(self):
        fields_by_model = {
            Category: {},
            Brand: {},
            VariantType: {},
            Product: {"category": self.child, "brand": self.brand, "price": 25},
        }
        for model, fields in fields_by_model.items():
            with self.subTest(model=model.__name__):
                for name, slug in (
                    ("Demo-Item", "demo-item"),
                    ("Demo Item", "demo-item-2"),
                    ("DEMO ITEM!", "demo-item-3"),
                ):
                    item = model.objects.create(name=name, **fields)
                    self.assertEqual(item.slug, slug)
                    item.name = f"{name} updated"
                    item.save()
                    item.refresh_from_db()
                    self.assertEqual(item.slug, slug)

    def test_administration_requires_admin_role_and_mutations_require_csrf(self):
        paths = [
            reverse(f"accounts:{name}") for name in (
                "administration", "manage_products", "manage_categories", "manage_brands",
                "manage_variant_types", "manage_product_variants", "manage_users", "add_variant_type",
            )
        ]
        self.client.logout()
        for url in paths:
            self.assertRedirects(
                self.client.get(url), f"{reverse('accounts:login')}?next={url}",
            )
        for user in (self.user, self.coach):
            self.client.force_login(user)
            for url in paths:
                self.assertRedirects(self.client.get(url), reverse("accounts:overview"))
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.admin)
        self.assertEqual(csrf_client.post(paths[-1], {"name": "Material"}).status_code, 403)
        self.assertFalse(VariantType.objects.filter(slug="material").exists())

    def test_existing_product_accepts_an_additional_gallery_photo(self):
        edit_url = reverse("accounts:edit_product", args=[self.product.pk])
        add_url = reverse("accounts:add_product_image", args=[self.product.pk])
        self.assertContains(self.client.get(edit_url), "Add Photo")
        self.assertNotContains(self.client.get(edit_url), "Add Variant")
        self.assertContains(self.client.get(add_url), 'enctype="multipart/form-data"')
        image_buffer = BytesIO()
        Image.new("RGB", (8, 8)).save(image_buffer, "PNG")
        self.product.images.create(
            image="products/existing.png", alt_text="Front", position=7,
        )
        with TemporaryDirectory() as media_root, self.settings(MEDIA_ROOT=media_root):
            bad_response = self.client.post(add_url, {
                "image": SimpleUploadedFile("bad.png", b"invalid"), "alt_text": "Side",
            })
            self.assertEqual(bad_response.status_code, 200)
            self.assertEqual(self.product.images.count(), 1)
            response = self.client.post(add_url, {
                "image": SimpleUploadedFile("side.png", image_buffer.getvalue()),
                "alt_text": "Side view",
            })
            self.assertRedirects(response, edit_url)
            self.assertContains(self.client.get(edit_url), 'alt="Side view"')
        self.assertEqual(self.product.images.get(alt_text="Side view").position, 8)

    def test_add_user_can_create_a_coach_and_show_the_workspace_link(self):
        response = self.client.post(reverse("accounts:add_user"), {
            "username": "new-coach",
            "first_name": "Alex",
            "last_name": "Athlete",
            "email": "alex@example.com",
            "password1": "Long+DemoPassword9",
            "password2": "Long+DemoPassword9",
            "role": "Coach",
        })
        self.assertRedirects(response, reverse("accounts:manage_users"))
        coach = User.objects.get(username="new-coach")
        self.assertCountEqual(coach.groups.values_list("name", flat=True), ["User", "Coach"])
        self.client.force_login(coach)
        self.assertContains(self.client.get(reverse("home:index")), "Coach Workspace")
        self.assertEqual(self.client.get(reverse("accounts:coach_dashboard")).status_code, 200)
        self.assertRedirects(
            self.client.get(reverse("accounts:administration")), reverse("accounts:overview"),
        )

    def test_owner_can_assign_catalogue_manager_but_manager_cannot_manage_users(self):
        edit_url = reverse("accounts:edit_user", args=[self.user.pk])
        fields = {
            "first_name": "Demo",
            "last_name": "User",
            "email": "demo@example.com",
            "is_active": "active",
            "role": "Catalogue Manager",
        }

        self.client.force_login(self.manager)
        self.assertEqual(
            self.client.get(reverse("accounts:manage_products")).status_code,
            200,
        )

        response = self.client.get(reverse("accounts:manage_users"), follow=True)
        self.assertRedirects(response, reverse("accounts:overview"))
        self.assertContains(response, "You do not have permission to access that page.")
        self.assertEqual(self.client.post(edit_url, fields).status_code, 403)
        self.assertFalse(
            self.user.groups.filter(name="Catalogue Manager").exists()
        )

        self.client.force_login(self.admin)
        self.assertRedirects(
            self.client.post(edit_url, fields),
            reverse("accounts:manage_users"),
        )
        self.assertTrue(
            self.user.groups.filter(name="Catalogue Manager").exists()
        )

    def test_search_ranks_prefix_before_substring_and_matches_all_words(self):
        Brand.objects.create(name="Animal")
        Brand.objects.create(name="Myprotein")
        Brand.objects.create(name="Optimum Nutrition")
        url = reverse("accounts:manage_brands")
        response = self.client.get(url, {"q": "m"})
        self.assertEqual(
            [row.name for row in response.context["page_obj"]],
            ["Myprotein", "Animal", "Optimum Nutrition"],
        )
        response = self.client.get(url, {"q": "opt nutrition"})
        self.assertEqual([row.name for row in response.context["page_obj"]], ["Optimum Nutrition"])
        self.assertNotContains(response, "Used in products")

    def test_product_search_includes_both_sku_levels_and_description(self):
        self.product.sku = "BAR-BASE"
        self.product.save(update_fields=["sku"])
        ProductVariant.objects.create(product=self.product, name="Wood", sku="BAR-WOOD")
        ProductVariant.objects.create(product=self.product, name="Steel", sku="BAR-STEEL")
        url = reverse("accounts:manage_products")
        for term in ("BAR-BASE", "BAR-WOOD", "equipment BAR"):
            with self.subTest(term=term):
                response = self.client.get(url, {"q": term, "brand": self.brand.pk})
                self.assertEqual(list(response.context["page_obj"]), [self.product])
                self.assertNotContains(response, "<div>BAR-WOOD</div>", html=True)
                self.assertContains(response, "bar-base")
                self.assertNotContains(response, "Training equipment.")

    def test_edit_and_delete_keep_product_list_query(self):
        query = f"?page=2&brand={self.brand.pk}&q=Bar"
        list_url = reverse("accounts:manage_products") + query
        edit_url = reverse("accounts:edit_product", args=[self.product.pk]) + query
        delete_url = reverse("accounts:delete_product", args=[self.product.pk]) + query
        escaped_list = list_url.replace("&", "&amp;")
        self.assertContains(self.client.get(edit_url), f'href="{escaped_list}"')
        self.assertContains(self.client.get(delete_url), f'href="{escaped_list}"')
        self.assertTrue(Product.objects.filter(pk=self.product.pk).exists())
        response = self.client.post(edit_url, {
            "name": self.product.name, "sku": "BAR-BASE", "description": "Equipment.",
            "category": self.child.pk, "brand": self.brand.pk,
            "price": "25.00", "stock": 5, "variant_type": "colour", "is_active": "on",
        })
        self.assertRedirects(response, list_url)
        self.product.refresh_from_db()
        self.assertEqual(self.product.sku, "doorway-bar")
        self.assertRedirects(self.client.post(delete_url), list_url)
        self.assertFalse(Product.objects.filter(pk=self.product.pk).exists())

    def test_catalogue_brand_and_variant_type_dropdowns(self):
        other = Brand.objects.create(name="Other Brand")
        response = self.client.get(reverse("accounts:manage_brands"), {"brand": other.pk})
        self.assertEqual(list(response.context["page_obj"]), [other])
        custom = VariantType.objects.create(name="Material")
        response = self.client.get(reverse("accounts:manage_variant_types"), {"origin": "custom"})
        self.assertEqual(list(response.context["page_obj"]), [custom])
        url = reverse("accounts:delete_variant_type", args=[custom.pk])
        self.assertContains(self.client.get(url), "Material")
        self.assertTrue(VariantType.objects.filter(pk=custom.pk).exists())
        self.assertRedirects(self.client.post(url), reverse("accounts:manage_variant_types"))
        builtin = VariantType.objects.get(slug="colour")
        response = self.client.post(reverse("accounts:delete_variant_type", args=[builtin.pk]))
        self.assertContains(response, "built-in type")
        self.assertTrue(VariantType.objects.filter(pk=builtin.pk).exists())

    def test_generated_sku_stays_stable_and_has_unique_suffix(self):
        product = Product.objects.create(
            name=self.product.name, brand=self.brand, category=self.child, price=25,
        )
        self.assertEqual(product.sku, "doorway-bar-2")
        product.name = "Renamed"
        product.save()
        product.refresh_from_db()
        self.assertEqual(product.sku, "doorway-bar-2")

class AnalyticsCategoryFilterTests(TestCase):
    def test_category_views_include_selected_category_and_its_children(self):
        owner = User.objects.create_user(username="analytics-owner")
        owner.groups.add(Group.objects.get(name="Owner"))
        self.client.force_login(owner)

        nutrition = Category.objects.create(name="Sports Nutrition")
        protein = Category.objects.create(name="Protein", parent=nutrition)
        equipment = Category.objects.create(name="Training Equipment")

        for category in (nutrition, protein, equipment):
            CategoryView.objects.create(category=category)

        today = timezone.localdate().isoformat()
        response = self.client.get(
            reverse("accounts:analytics_data"),
            {"start": today, "end": today, "category": nutrition.pk},
        )

        self.assertEqual(response.status_code, 200)
        category_ids = {
            row["category_id"]
            for row in response.json()["most_viewed_categories"]
        }
        self.assertEqual(category_ids, {nutrition.pk, protein.pk})
