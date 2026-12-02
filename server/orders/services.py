"""Business rules for orders. Views and API endpoints call these functions so the
rules live in ONE place (and can be unit-tested without a browser)."""
from decimal import Decimal

from django.db import transaction

from menu.models import MenuItem

from .models import Order, OrderItem


class OrderError(Exception):
    """Raised when an order or a status change breaks a business rule."""


@transaction.atomic
def create_order(user, lines, notes=""):
    """Create an order for `user`.

    `lines` is a list of (menu_item_id, quantity) pairs. Totals are ALWAYS
    computed here on the server from database prices - never trusted from the client.
    Raises OrderError (and saves nothing) if any line is invalid.
    """
    if not lines:
        raise OrderError("An order needs at least one item.")

    # Merge duplicate menu items into one line.
    merged = {}
    for menu_item_id, quantity in lines:
        if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity < 1:
            raise OrderError("Quantity must be a whole number of at least 1.")
        merged[menu_item_id] = merged.get(menu_item_id, 0) + quantity

    order = Order.objects.create(user=user, notes=notes[:255])
    total = Decimal("0.00")

    for menu_item_id, quantity in merged.items():
        try:
            item = MenuItem.objects.select_for_update().get(pk=menu_item_id)
        except MenuItem.DoesNotExist:
            raise OrderError(f"Menu item {menu_item_id} does not exist.")

        if not item.is_available:
            raise OrderError(f"'{item.name}' is currently unavailable.")
        if item.stock_quantity < quantity:
            raise OrderError(
                f"Only {item.stock_quantity} of '{item.name}' left; you asked for {quantity}."
            )

        OrderItem.objects.create(
            order=order,
            menu_item=item,
            item_name=item.name,
            unit_price=item.price,
            quantity=quantity,
        )
        total += item.price * quantity

        item.stock_quantity -= quantity
        if item.stock_quantity == 0:
            item.is_available = False  # sold out
        item.save()

    order.total_amount = total
    order.save()
    return order


@transaction.atomic
def change_status(order, new_status):
    """Move an order to `new_status` if the workflow allows it."""
    order = Order.objects.select_for_update().get(pk=order.pk)
    if new_status not in Order.Status.values:
        raise OrderError(f"'{new_status}' is not a valid status.")
    if not order.can_transition_to(new_status):
        raise OrderError(
            f"Cannot change a {order.get_status_display()} order to {new_status.title()}."
        )

    if new_status == Order.Status.CANCELLED:
        # Put the stock back so the items can be sold again.
        for line in order.items.select_related("menu_item"):
            item = MenuItem.objects.select_for_update().get(pk=line.menu_item_id)
            item.stock_quantity += line.quantity
            item.save()

    order.status = new_status
    order.save()
    return order
