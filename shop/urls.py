from django.urls import path

from . import views

app_name = "shop"

urlpatterns = [
    path("", views.product_list, name="product_list"),
    path("favourites/", views.favourite_list, name="favourites"),
    path(
        "favourites/toggle/<int:product_id>/",
        views.toggle_favourite,
        name="toggle_favourite",
    ),
    path(
        "products/<slug:slug>/",
        views.product_detail,
        name="product_detail",
    ),
]