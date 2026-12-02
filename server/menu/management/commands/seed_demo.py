"""Create demo menu items and demo accounts so the system can be shown right away.

Usage:  python manage.py seed_demo
Safe to run more than once (it will not create duplicates).
"""
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from menu.models import MenuItem

MENU = [
    ("Espresso", "COFFEE", "Double shot, bold and short", "90.00", 50),
    ("Americano", "COFFEE", "Espresso with hot water", "100.00", 50),
    ("Caffe Latte", "COFFEE", "Espresso with steamed milk", "130.00", 40),
    ("Spanish Latte", "COFFEE", "Sweet condensed-milk latte", "150.00", 40),
    ("Iced Mocha", "COFFEE", "Chocolate, espresso, milk, ice", "155.00", 30),
    ("Matcha Latte", "TEA", "Ceremonial-grade matcha with milk", "145.00", 25),
    ("Chamomile Tea", "TEA", "Hot, caffeine-free", "90.00", 20),
    ("Butter Croissant", "PASTRY", "Baked this morning", "85.00", 20),
    ("Ensaymada", "PASTRY", "Soft, buttery, cheese on top", "75.00", 20),
    ("Blueberry Muffin", "PASTRY", "With a crumb top", "80.00", 15),
]

# Demo accounts - change these passwords (or delete the users) before any real use.
DEMO_STAFF = ("barista", "barista@brewdesk.local", "Barista#2026")
DEMO_CUSTOMER = ("customer1", "customer1@brewdesk.local", "Customer#2026")


class Command(BaseCommand):
    help = "Seed demo menu items and demo staff/customer accounts."

    def handle(self, *args, **options):
        created = 0
        for name, category, description, price, stock in MENU:
            _, was_created = MenuItem.objects.get_or_create(
                name=name,
                defaults={
                    "category": category,
                    "description": description,
                    "price": price,
                    "stock_quantity": stock,
                },
            )
            created += was_created
        self.stdout.write(f"Menu items created: {created} (existing ones were left alone)")

        username, email, password = DEMO_STAFF
        if not User.objects.filter(username=username).exists():
            User.objects.create_user(username, email, password, is_staff=True)
            self.stdout.write(f"Staff account created: {username} / {password}")

        username, email, password = DEMO_CUSTOMER
        if not User.objects.filter(username=username).exists():
            User.objects.create_user(username, email, password)
            self.stdout.write(f"Customer account created: {username} / {password}")
