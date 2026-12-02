from .cart import Cart


def cart_count(request):
    """Makes `cart_count` available in every template (used by the navbar)."""
    return {"cart_count": Cart(request).count()}
