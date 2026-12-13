from django.urls import path

from . import views
from .uploaded_images import uploaded_product_image

app_name = "shop"

urlpatterns = [
    path("uploaded-images/<uuid:image_id>/", uploaded_product_image, name="uploaded_product_image"),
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
    path(
        "products/<slug:slug>/review/",
        views.save_product_review,
        name="save_product_review",
    ),
]