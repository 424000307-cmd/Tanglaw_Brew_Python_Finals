"""Turn model objects into plain dicts for JSON (money is sent as a string to avoid
floating-point rounding errors)."""


def menu_item_to_dict(item):
    return {
        "id": item.pk,
        "name": item.name,
        "category": item.category,
        "category_label": item.get_category_display(),
        "description": item.description,
        "price": str(item.price),
        "stock_quantity": item.stock_quantity,
        "is_available": item.is_available,
    }


def order_to_dict(order):
    return {
        "id": order.pk,
        "customer": order.user.username,
        "status": order.status,
        "status_label": order.get_status_display(),
        "next_statuses": order.next_statuses(),
        "total_amount": str(order.total_amount),
        "notes": order.notes,
        "created_at": order.created_at.isoformat(),
        "items": [
            {
                "name": line.item_name,
                "quantity": line.quantity,
                "unit_price": str(line.unit_price),
                "line_total": str(line.line_total),
            }
            for line in order.items.all()
        ],
    }
