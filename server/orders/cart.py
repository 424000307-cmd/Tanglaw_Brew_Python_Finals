"""A tiny session-based shopping cart: {menu_item_id: quantity} stored in the session."""
from decimal import Decimal

from menu.models import MenuItem

SESSION_KEY = "cart"


class Cart:
    def __init__(self, request):
        self.session = request.session
        self.data = self.session.get(SESSION_KEY, {})

    def _save(self):
        self.session[SESSION_KEY] = self.data
        self.session.modified = True

    def add(self, menu_item_id, quantity):
        key = str(menu_item_id)
        self.data[key] = self.data.get(key, 0) + quantity
        self._save()

    def set_quantity(self, menu_item_id, quantity):
        key = str(menu_item_id)
        if quantity <= 0:
            self.data.pop(key, None)
        else:
            self.data[key] = quantity
        self._save()

    def remove(self, menu_item_id):
        self.data.pop(str(menu_item_id), None)
        self._save()

    def clear(self):
        self.data = {}
        self._save()

    def count(self):
        return sum(self.data.values())

    def as_pairs(self):
        """[(menu_item_id, quantity), ...] ready for services.create_order()."""
        return [(int(k), v) for k, v in self.data.items()]

    def lines(self):
        """Cart lines with prices re-read from the DB (so totals are server-side)."""
        items = MenuItem.objects.in_bulk([int(k) for k in self.data])
        result = []
        for key, quantity in self.data.items():
            item = items.get(int(key))
            if item is None:
                continue
            result.append(
                {"item": item, "quantity": quantity, "line_total": item.price * quantity}
            )
        return result

    def total(self):
        return sum((line["line_total"] for line in self.lines()), Decimal("0.00"))
