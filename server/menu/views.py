from django.shortcuts import render

from .models import MenuItem


def menu_list(request):
    """Public menu page with category filter and name search."""
    items = MenuItem.objects.all()

    category = request.GET.get("category", "")
    if category in MenuItem.Category.values:
        items = items.filter(category=category)
    else:
        category = ""

    query = request.GET.get("q", "").strip()
    if query:
        items = items.filter(name__icontains=query)

    context = {
        "items": items,
        "categories": MenuItem.Category.choices,
        "active_category": category,
        "query": query,
    }
    return render(request, "menu/menu_list.html", context)
