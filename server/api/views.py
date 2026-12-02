from decimal import Decimal, InvalidOperation

from django.contrib.auth import authenticate as django_authenticate
from django.core.exceptions import ValidationError
from django.db.models import Count, Sum
from django.utils import timezone

from accounts.models import ApiToken
from menu.models import MenuItem
from orders.models import Order
from orders.services import OrderError, change_status, create_order

from .auth import ApiError, api_view, authenticate, require_login, require_staff
from .serializers import menu_item_to_dict, order_to_dict

from django.http import JsonResponse


# ------------------------------------------------------------------ auth
@api_view(["POST"])
def login(request):
    username = request.json.get("username", "")
    password = request.json.get("password", "")
    if not username or not password:
        raise ApiError(400, "Username and password are required.")

    user = django_authenticate(request, username=username, password=password)
    if user is None:
        raise ApiError(401, "Wrong username or password.")

    token = ApiToken.issue_for(user)
    return JsonResponse(
        {"token": token.key, "user": {"username": user.username, "is_staff": user.is_staff}}
    )


@api_view(["POST"])
def logout(request):
    user = require_login(request)
    ApiToken.objects.filter(user=user).delete()
    return JsonResponse({"detail": "Logged out."})


# ------------------------------------------------------------------ menu
def _clean_menu_fields(data, partial):
    """Validate/convert menu fields from JSON. Returns a dict of clean values."""
    clean, problems = {}, {}

    if "name" in data or not partial:
        name = str(data.get("name", "")).strip()
        if not name:
            problems["name"] = "Name is required."
        else:
            clean["name"] = name

    if "category" in data or not partial:
        category = data.get("category", "")
        if category not in MenuItem.Category.values:
            problems["category"] = f"Must be one of: {', '.join(MenuItem.Category.values)}."
        else:
            clean["category"] = category

    if "price" in data or not partial:
        try:
            price = Decimal(str(data.get("price")))
            if price <= 0 or price.as_tuple().exponent < -2:
                raise InvalidOperation
            clean["price"] = price
        except (InvalidOperation, TypeError):
            problems["price"] = "Price must be a positive amount with at most 2 decimals."

    if "stock_quantity" in data or not partial:
        stock = data.get("stock_quantity", 0)
        if not isinstance(stock, int) or isinstance(stock, bool) or stock < 0:
            problems["stock_quantity"] = "Stock must be a whole number, 0 or more."
        else:
            clean["stock_quantity"] = stock

    if "description" in data:
        clean["description"] = str(data["description"])[:255]

    if "is_available" in data:
        if not isinstance(data["is_available"], bool):
            problems["is_available"] = "Must be true or false."
        else:
            clean["is_available"] = data["is_available"]

    if problems:
        raise ApiError(400, "Invalid menu item data.", problems)
    return clean


@api_view(["GET", "POST"])
def menu_collection(request):
    if request.method == "GET":
        items = MenuItem.objects.all()
        category = request.GET.get("category")
        if category:
            items = items.filter(category=category)
        return JsonResponse({"results": [menu_item_to_dict(i) for i in items]})

    require_staff(request)
    clean = _clean_menu_fields(request.json, partial=False)
    if MenuItem.objects.filter(name__iexact=clean["name"]).exists():
        raise ApiError(409, f"A menu item named '{clean['name']}' already exists.")
    item = MenuItem.objects.create(**clean)
    return JsonResponse(menu_item_to_dict(item), status=201)


def _get_menu_item(item_id):
    try:
        return MenuItem.objects.get(pk=item_id)
    except MenuItem.DoesNotExist:
        raise ApiError(404, f"Menu item {item_id} not found.")


@api_view(["GET", "PATCH"])
def menu_detail(request, item_id):
    item = _get_menu_item(item_id)
    if request.method == "GET":
        return JsonResponse(menu_item_to_dict(item))

    require_staff(request)
    clean = _clean_menu_fields(request.json, partial=True)
    if not clean:
        raise ApiError(400, "Nothing to update.")
    new_name = clean.get("name")
    if new_name and MenuItem.objects.filter(name__iexact=new_name).exclude(pk=item.pk).exists():
        raise ApiError(409, f"A menu item named '{new_name}' already exists.")

    for field, value in clean.items():
        setattr(item, field, value)
    if item.stock_quantity == 0 and "is_available" not in clean:
        item.is_available = False  # sold out -> switch off automatically
    if item.is_available and item.stock_quantity == 0:
        raise ApiError(409, "Cannot mark an item with 0 stock as available. Add stock first.")
    item.save()
    return JsonResponse(menu_item_to_dict(item))


@api_view(["POST"])
def menu_toggle(request, item_id):
    """Flip Available <-> Out of Stock."""
    require_staff(request)
    item = _get_menu_item(item_id)
    if not item.is_available and item.stock_quantity == 0:
        raise ApiError(409, "This item has 0 stock. Add stock before making it available.")
    item.is_available = not item.is_available
    item.save()
    return JsonResponse(menu_item_to_dict(item))


# ---------------------------------------------------------------- orders
@api_view(["GET", "POST"])
def order_collection(request):
    user = require_login(request)

    if request.method == "GET":
        orders = Order.objects.select_related("user").prefetch_related("items")
        if not user.is_staff:
            orders = orders.filter(user=user)  # customers only ever see their own

        status = request.GET.get("status")
        if status:
            if status not in Order.Status.values:
                raise ApiError(400, f"Unknown status '{status}'.")
            orders = orders.filter(status=status)
        if request.GET.get("active") == "1":
            orders = orders.filter(status__in=Order.ACTIVE_STATUSES)
        if request.GET.get("today") == "1":
            orders = orders.filter(created_at__date=timezone.localdate())
        return JsonResponse({"results": [order_to_dict(o) for o in orders]})

    raw_items = request.json.get("items")
    if not isinstance(raw_items, list) or not raw_items:
        raise ApiError(400, "'items' must be a non-empty list of {menu_item_id, quantity}.")

    lines = []
    for entry in raw_items:
        if not isinstance(entry, dict) or "menu_item_id" not in entry or "quantity" not in entry:
            raise ApiError(400, "Each item needs 'menu_item_id' and 'quantity'.")
        if not isinstance(entry["menu_item_id"], int):
            raise ApiError(400, "'menu_item_id' must be a whole number.")
        lines.append((entry["menu_item_id"], entry["quantity"]))

    try:
        order = create_order(user, lines, notes=str(request.json.get("notes", "")))
    except OrderError as error:
        raise ApiError(400, str(error))
    return JsonResponse(order_to_dict(order), status=201)


def _get_order_for(user, order_id):
    qs = Order.objects.select_related("user").prefetch_related("items")
    try:
        order = qs.get(pk=order_id)
    except Order.DoesNotExist:
        raise ApiError(404, f"Order {order_id} not found.")
    if not user.is_staff and order.user_id != user.pk:
        raise ApiError(404, f"Order {order_id} not found.")  # don't reveal it exists
    return order


@api_view(["GET", "PATCH"])
def order_detail(request, order_id):
    user = require_login(request)
    order = _get_order_for(user, order_id)

    if request.method == "GET":
        return JsonResponse(order_to_dict(order))

    # PATCH: change status (staff only)
    require_staff(request)
    new_status = request.json.get("status")
    if not new_status:
        raise ApiError(400, "'status' is required.")
    try:
        order = change_status(order, str(new_status).upper())
    except OrderError as error:
        raise ApiError(409, str(error))
    order = _get_order_for(user, order.pk)  # reload with relations
    return JsonResponse(order_to_dict(order))


# --------------------------------------------------------------- summary
@api_view(["GET"])
def daily_summary(request):
    require_staff(request)
    today = timezone.localdate()
    todays = Order.objects.filter(created_at__date=today)

    by_status = {row["status"]: row["n"] for row in todays.values("status").annotate(n=Count("id"))}
    sales = todays.filter(status=Order.Status.COMPLETED).aggregate(total=Sum("total_amount"))["total"]
    active_now = Order.objects.filter(status__in=Order.ACTIVE_STATUSES).count()

    return JsonResponse(
        {
            "date": today.isoformat(),
            "orders_today": todays.count(),
            "active_orders": active_now,
            "completed_today": by_status.get("COMPLETED", 0),
            "cancelled_today": by_status.get("CANCELLED", 0),
            "total_sales": str((sales or Decimal("0")).quantize(Decimal("0.01"))),
        }
    )
