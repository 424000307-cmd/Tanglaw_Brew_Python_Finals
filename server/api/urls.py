from django.urls import path

from . import views

app_name = "api"

urlpatterns = [
    path("auth/login/", views.login, name="login"),
    path("auth/logout/", views.logout, name="logout"),
    path("menu/", views.menu_collection, name="menu"),
    path("menu/<int:item_id>/", views.menu_detail, name="menu_detail"),
    path("menu/<int:item_id>/toggle/", views.menu_toggle, name="menu_toggle"),
    path("orders/", views.order_collection, name="orders"),
    path("orders/<int:order_id>/", views.order_detail, name="order_detail"),
    path("summary/", views.daily_summary, name="summary"),
]
