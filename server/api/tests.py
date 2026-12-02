import json

from django.contrib.auth.models import User
from django.test import TestCase

from menu.models import MenuItem
from orders.models import Order


class ApiTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user("barista", password="pw12345!x", is_staff=True)
        self.ana = User.objects.create_user("ana", password="pw12345!x")
        self.ben = User.objects.create_user("ben", password="pw12345!x")
        self.latte = MenuItem.objects.create(name="Latte", category="COFFEE", price="130.00", stock_quantity=5)

    # helpers
    def login(self, username):
        r = self.client.post("/api/auth/login/", json.dumps({"username": username, "password": "pw12345!x"}),
                             content_type="application/json")
        self.assertEqual(r.status_code, 200)
        return {"HTTP_AUTHORIZATION": f"Token {r.json()['token']}"}

    def send(self, method, url, data=None, headers=None):
        return getattr(self.client, method)(
            url, json.dumps(data) if data is not None else "", content_type="application/json", **(headers or {})
        )

    # auth
    def test_login_wrong_password_is_401(self):
        r = self.send("post", "/api/auth/login/", {"username": "ana", "password": "nope"})
        self.assertEqual(r.status_code, 401)
        self.assertIn("error", r.json())

    def test_bad_json_is_400(self):
        r = self.client.post("/api/auth/login/", "{not json", content_type="application/json")
        self.assertEqual(r.status_code, 400)

    def test_orders_require_token(self):
        self.assertEqual(self.client.get("/api/orders/").status_code, 401)
        r = self.client.get("/api/orders/", HTTP_AUTHORIZATION="Token bogus")
        self.assertEqual(r.status_code, 401)

    def test_wrong_method_is_405(self):
        self.assertEqual(self.client.delete("/api/menu/").status_code, 405)

    # menu
    def test_menu_list_is_public(self):
        r = self.client.get("/api/menu/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["results"][0]["name"], "Latte")

    def test_customer_cannot_edit_menu_but_staff_can(self):
        ana = self.login("ana")
        r = self.send("post", f"/api/menu/{self.latte.pk}/toggle/", headers=ana)
        self.assertEqual(r.status_code, 403)
        barista = self.login("barista")
        r = self.send("post", f"/api/menu/{self.latte.pk}/toggle/", headers=barista)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()["is_available"])

    def test_staff_creates_item_with_validation(self):
        h = self.login("barista")
        bad = self.send("post", "/api/menu/", {"name": "X", "category": "NOPE", "price": "-1"}, h)
        self.assertEqual(bad.status_code, 400)
        self.assertIn("category", bad.json()["details"])
        good = self.send("post", "/api/menu/", {"name": "Mocha", "category": "COFFEE", "price": "150.00", "stock_quantity": 10}, h)
        self.assertEqual(good.status_code, 201)
        dup = self.send("post", "/api/menu/", {"name": "mocha", "category": "COFFEE", "price": "150", "stock_quantity": 1}, h)
        self.assertEqual(dup.status_code, 409)

    # orders
    def test_create_order_and_staff_flow(self):
        ana = self.login("ana")
        r = self.send("post", "/api/orders/", {"items": [{"menu_item_id": self.latte.pk, "quantity": 2}]}, ana)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["total_amount"], "260.00")
        oid = r.json()["id"]

        # customer can't change status
        r = self.send("patch", f"/api/orders/{oid}/", {"status": "PREPARING"}, ana)
        self.assertEqual(r.status_code, 403)

        staff = self.login("barista")
        r = self.send("patch", f"/api/orders/{oid}/", {"status": "COMPLETED"}, staff)
        self.assertEqual(r.status_code, 409)  # skipped steps
        r = self.send("patch", f"/api/orders/{oid}/", {"status": "PREPARING"}, staff)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "PREPARING")

    def test_order_validation_errors(self):
        ana = self.login("ana")
        r = self.send("post", "/api/orders/", {"items": []}, ana)
        self.assertEqual(r.status_code, 400)
        r = self.send("post", "/api/orders/", {"items": [{"menu_item_id": self.latte.pk, "quantity": 99}]}, ana)
        self.assertEqual(r.status_code, 400)
        r = self.send("post", "/api/orders/", {"items": [{"menu_item_id": 9999, "quantity": 1}]}, ana)
        self.assertEqual(r.status_code, 400)

    def test_customers_only_see_own_orders(self):
        ana, ben = self.login("ana"), self.login("ben")
        r = self.send("post", "/api/orders/", {"items": [{"menu_item_id": self.latte.pk, "quantity": 1}]}, ana)
        oid = r.json()["id"]
        self.assertEqual(self.client.get("/api/orders/", **ben).json()["results"], [])
        self.assertEqual(self.client.get(f"/api/orders/{oid}/", **ben).status_code, 404)
        self.assertEqual(len(self.client.get("/api/orders/", **self.login("barista")).json()["results"]), 1)

    # summary
    def test_daily_summary(self):
        ana = self.login("ana")
        staff = self.login("barista")
        for _ in range(2):
            oid = self.send("post", "/api/orders/", {"items": [{"menu_item_id": self.latte.pk, "quantity": 1}]}, ana).json()["id"]
        for status in ("PREPARING", "READY", "COMPLETED"):
            self.send("patch", f"/api/orders/{oid}/", {"status": status}, staff)
        data = self.client.get("/api/summary/", **staff).json()
        self.assertEqual(data["orders_today"], 2)
        self.assertEqual(data["completed_today"], 1)
        self.assertEqual(data["active_orders"], 1)
        self.assertEqual(data["total_sales"], "130.00")
        self.assertEqual(self.client.get("/api/summary/", **ana).status_code, 403)
