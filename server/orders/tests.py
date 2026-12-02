from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from menu.models import MenuItem

from .models import Order
from .services import OrderError, change_status, create_order


class OrderServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ana", password="pw12345!x")
        self.latte = MenuItem.objects.create(name="Latte", category="COFFEE", price="130.00", stock_quantity=5)
        self.muffin = MenuItem.objects.create(name="Muffin", category="PASTRY", price="80.00", stock_quantity=1)

    def test_total_is_computed_on_the_server(self):
        order = create_order(self.user, [(self.latte.pk, 2), (self.muffin.pk, 1)])
        self.assertEqual(order.total_amount, Decimal("340.00"))
        self.assertEqual(order.items.count(), 2)

    def test_stock_is_reduced_and_sold_out_items_switch_off(self):
        create_order(self.user, [(self.muffin.pk, 1)])
        self.muffin.refresh_from_db()
        self.assertEqual(self.muffin.stock_quantity, 0)
        self.assertFalse(self.muffin.is_available)

    def test_cannot_order_more_than_stock_and_nothing_is_saved(self):
        with self.assertRaises(OrderError):
            create_order(self.user, [(self.latte.pk, 1), (self.muffin.pk, 5)])
        self.assertEqual(Order.objects.count(), 0)
        self.latte.refresh_from_db()
        self.assertEqual(self.latte.stock_quantity, 5)  # rolled back

    def test_status_workflow_and_invalid_jump(self):
        order = create_order(self.user, [(self.latte.pk, 1)])
        with self.assertRaises(OrderError):
            change_status(order, "COMPLETED")  # can't skip steps
        for status in ("PREPARING", "READY", "COMPLETED"):
            order = change_status(order, status)
        self.assertEqual(order.status, "COMPLETED")

    def test_cancel_restores_stock(self):
        order = create_order(self.user, [(self.latte.pk, 2)])
        change_status(order, "CANCELLED")
        self.latte.refresh_from_db()
        self.assertEqual(self.latte.stock_quantity, 5)


class CustomerWebTests(TestCase):
    def setUp(self):
        self.ana = User.objects.create_user("ana", password="pw12345!x")
        self.ben = User.objects.create_user("ben", password="pw12345!x")
        self.latte = MenuItem.objects.create(name="Latte", category="COFFEE", price="130.00", stock_quantity=5)

    def test_history_requires_login(self):
        response = self.client.get(reverse("orders:history"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response["Location"])

    def test_cart_to_checkout_flow(self):
        self.client.login(username="ana", password="pw12345!x")
        self.client.post(reverse("orders:cart_add", args=[self.latte.pk]), {"quantity": 2})
        response = self.client.post(reverse("orders:checkout"))
        order = Order.objects.get()
        self.assertRedirects(response, reverse("orders:detail", args=[order.pk]))
        self.assertEqual(order.total_amount, Decimal("260.00"))

    def test_customer_cannot_open_someone_elses_order(self):
        order = create_order(self.ben, [(self.latte.pk, 1)])
        self.client.login(username="ana", password="pw12345!x")
        response = self.client.get(reverse("orders:detail", args=[order.pk]))
        self.assertEqual(response.status_code, 404)

    def test_menu_filter_by_category(self):
        MenuItem.objects.create(name="Muffin", category="PASTRY", price="80.00", stock_quantity=3)
        response = self.client.get(reverse("menu:list"), {"category": "PASTRY"})
        self.assertContains(response, "Muffin")
        self.assertNotContains(response, "Latte")
