from django.urls import path

from . import views

app_name = "cart"

urlpatterns = [
    path("", views.cart_detail, name="detail"),
    path("add/<int:product_id>/", views.cart_add, name="add"),
    path("update/<str:key>/", views.cart_update, name="update"),
    path("remove/<str:key>/", views.cart_remove, name="remove"),
    path("undo/", views.cart_undo, name="undo"),
    path("checkout/", views.checkout, name="checkout"),
    path("checkout/card/", views.card_payment, name="card_payment"),
    path(
        "checkout/confirmation/",
        views.guest_order_confirmation,
        name="guest_order_confirmation",
    ),
    path("orders/", views.order_history, name="orders"),
    path("orders/items/<int:item_id>/again/", views.order_again, name="order_again"),
]