from django.urls import path

from . import views


urlpatterns = [
    path("", views.get_cart, name="get_cart"),
    path("items/", views.cart_items, name="cart_items"),
    path("items/<int:item_id>/", views.cart_item_detail, name="cart_item_detail"),
]