from datetime import timedelta

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from cart.models import Order, OrderItem


class OrderPermissionsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.customer = User.objects.create_user(username="order-customer")
        cls.manager = User.objects.create_user(username="order-manager")
        cls.manager.groups.add(Group.objects.get(name="Catalogue Manager"))
        cls.owner = User.objects.create_user(username="order-owner")
        cls.owner.groups.add(Group.objects.get(name="Owner"))

        cls.order = Order.objects.create(
            user=cls.customer,
            total="29.00",
            payment_method="cash_on_delivery",
            delivery_details={
                "full_name": "Example Customer",
                "email": "private@example.test",
                "phone": "2100000000",
                "shipping_address": "Private Street 12",
            },
        )
        OrderItem.objects.create(
            order=cls.order, product_name="Pull-up bar", sku="BAR-01",
            quantity=2, unit_price="14.50",
        )

    def test_manager_sees_order_items_and_cannot_search_customer_data(self):
        self.client.force_login(self.manager)
        listing_url = reverse("accounts:manage_orders")
        listing = self.client.get(listing_url, {"q": str(self.order.pk)})
        self.assertContains(listing, f"Order #{self.order.pk}")
        self.assertNotContains(listing, "Example Customer")
        search = self.client.get(listing_url, {"q": "private@example.test"})
        self.assertContains(search, "No orders found.")

        detail = self.client.get(reverse("accounts:manage_order_detail", args=[self.order.pk]))
        self.assertContains(detail, "Pull-up bar")
        self.assertContains(detail, "BAR-01")
        for value in ("private@example.test", "2100000000", "Private Street 12", "€14.50"):
            self.assertNotContains(detail, value)
        self.assertRedirects(
            self.client.get(reverse("accounts:manage_users")), reverse("accounts:overview"),
        )
        self.assertEqual(self.client.get(reverse("accounts:analytics_data")).status_code, 403)

    def test_owner_retains_customer_search_and_order_details(self):
        self.client.force_login(self.owner)
        listing = self.client.get(reverse("accounts:manage_orders"), {"q": "private@example.test"})
        self.assertContains(listing, "Example Customer")
        detail = self.client.get(reverse("accounts:manage_order_detail", args=[self.order.pk]))
        self.assertContains(detail, "private@example.test")
        self.assertContains(detail, "Private Street 12")

    def test_regular_user_cannot_open_administration_orders(self):
        self.client.force_login(self.customer)
        self.assertRedirects(
            self.client.get(reverse("accounts:manage_orders")), reverse("accounts:overview"),
        )
        detail = reverse("accounts:manage_order_detail", args=[self.order.pk])
        self.assertRedirects(self.client.get(detail), reverse("accounts:overview"))

    def test_manager_can_sort_and_filter_without_a_search_term(self):
        Order.objects.filter(pk=self.order.pk).update(
            created_at=timezone.now() - timedelta(days=2),
        )
        newest = Order.objects.create(user=self.customer, total="10.00")
        self.client.force_login(self.manager)
        url = reverse("accounts:manage_orders")

        response = self.client.get(url)
        self.assertEqual(list(response.context["page_obj"]), [newest, self.order])

        response = self.client.get(url, {"sort": "oldest"})
        self.assertEqual(list(response.context["page_obj"]), [self.order, newest])
        self.assertIn("sort=oldest", response.context["filter_query"])

        today = timezone.localdate(newest.created_at).isoformat()
        response = self.client.get(url, {"start": today, "sort": "oldest"})
        self.assertEqual(list(response.context["page_obj"]), [newest])
        self.assertIn(f"start={today}", response.context["filter_query"])
        self.assertIn(f"start={today}", response.context["list_query"])

    def test_orders_reject_a_reversed_date_range(self):
        self.client.force_login(self.owner)
        response = self.client.get(
            reverse("accounts:manage_orders"),
            {"start": "2026-12-13", "end": "2026-12-12"},
        )
        self.assertFormError(
            response.context["filters"],
            "end",
            "Choose a date on or after the start date.",
        )
