from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from menu.models import MenuItem

from .cart import Cart
from .models import Order
from .services import OrderError, create_order


@require_POST
@login_required
def cart_add(request, item_id):
    item = get_object_or_404(MenuItem, pk=item_id)
    try:
        quantity = int(request.POST.get("quantity", 1))
    except ValueError:
        quantity = 0
    if quantity < 1:
        messages.error(request, "Please enter a quantity of at least 1.")
        return redirect("menu:list")
    if not item.can_order(quantity):
        messages.error(request, f"Sorry, '{item.name}' is not available in that amount.")
        return redirect("menu:list")

    Cart(request).add(item.pk, quantity)
    messages.success(request, f"Added {quantity} x {item.name} to your order.")
    return redirect("menu:list")


@login_required
def cart_view(request):
    cart = Cart(request)
    return render(request, "orders/cart.html", {"lines": cart.lines(), "total": cart.total()})


@require_POST
@login_required
def cart_update(request, item_id):
    try:
        quantity = int(request.POST.get("quantity", 0))
    except ValueError:
        quantity = 0
    Cart(request).set_quantity(item_id, quantity)  # 0 (or less) removes the line
    return redirect("orders:cart")


@require_POST
@login_required
def cart_remove(request, item_id):
    Cart(request).remove(item_id)
    return redirect("orders:cart")


@require_POST
@login_required
def checkout(request):
    cart = Cart(request)
    try:
        order = create_order(request.user, cart.as_pairs(), notes=request.POST.get("notes", ""))
    except OrderError as error:
        messages.error(request, str(error))
        return redirect("orders:cart")

    cart.clear()
    messages.success(request, f"Order #{order.pk} placed. We'll start on it shortly.")
    return redirect("orders:detail", order_id=order.pk)


@login_required
def order_history(request):
    orders = Order.objects.filter(user=request.user).prefetch_related("items")
    return render(request, "orders/history.html", {"orders": orders})


@login_required
def order_detail(request, order_id):
    # Filtering by user means customers can never open someone else's order (404).
    order = get_object_or_404(
        Order.objects.prefetch_related("items"), pk=order_id, user=request.user
    )
    return render(request, "orders/detail.html", {"order": order})
