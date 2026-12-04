from django.urls import path

from . import views

from django.contrib.auth.views import LoginView, LogoutView
from .forms import LoginForm

app_name = "accounts"

urlpatterns = [
    path("register/", views.register, name="register"),
    path(
        "login/",
        LoginView.as_view(
            template_name="accounts/login.html",
            authentication_form=LoginForm,
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path(
        "logout/",
        LogoutView.as_view(next_page="home:index"),
        name="logout",
    ),
    path("profile/", views.profile, name="profile"),
    path(
        "administration/",
        views.administration,
        name="administration",
    ),
    path(
        "administration/products/",
        views.manage_products,
        name="manage_products",
    ),
    path(
        "administration/categories/",
        views.manage_categories,
        name="manage_categories",
    ),
    path(
        "administration/brands/",
        views.manage_brands,
        name="manage_brands",
    ),
    path(
        "administration/brands/add/",
        views.add_brand,
        name="add_brand",
    ),
    path(
        "administration/brands/<int:brand_id>/edit/",
        views.edit_brand,
        name="edit_brand",
    ),
    path(
        "administration/brands/<int:brand_id>/delete/",
        views.delete_brand,
        name="delete_brand",
    ),
    path(
        "administration/users/",
        views.manage_users,
        name="manage_users",
    ),
    path(
        "administration/users/add/",
        views.add_user,
        name="add_user",
    ),
    path(
        "administration/users/<int:user_id>/edit/",
        views.edit_user,
        name="edit_user",
    ),
    path(
        "administration/users/<int:user_id>/delete/",
        views.delete_user,
        name="delete_user",
    ),
    path(
        "administration/categories/add/",
        views.add_category,
        name="add_category",
    ),
    path(
        "administration/categories/<int:category_id>/edit/",
        views.edit_category,
        name="edit_category",
    ),
        path(
        "administration/categories/<int:category_id>/delete/",
        views.delete_category,
        name="delete_category",
    ),
    path(
        "coach/",
        views.coach_dashboard,
        name="coach_dashboard",
    ),
    path("administration/variant-types/", views.manage_variant_types, name="manage_variant_types"),
    path("administration/variant-types/add/", views.add_variant_type, name="add_variant_type"),
    path(
        "administration/variant-types/<int:type_id>/edit/",
        views.edit_variant_type,
        name="edit_variant_type",
    ),
    path(
        "administration/variant-types/<int:type_id>/delete/",
        views.delete_variant_type,
        name="delete_variant_type",
    ),
    path("administration/variants/", views.manage_product_variants, name="manage_product_variants"),
    path(
        "administration/products/add/",
        views.add_product,
        name="add_product",
    ),
    path(
        "administration/products/suggestions/",
        views.product_suggestions,
        name="product_suggestions",
    ),
    path(
        "administration/products/<int:product_id>/edit/",
        views.edit_product,
        name="edit_product",
    ),
    path(
        "administration/products/<int:product_id>/delete/",
        views.delete_product,
        name="delete_product",
    ),
    path(
        "administration/products/<int:product_id>/images/add/",
        views.edit_product_image,
        name="add_product_image",
    ),
        path(
        "administration/products/<int:product_id>/images/<int:image_id>/delete/",
        views.delete_product_image,
        name="delete_product_image",
    ),
    path(
        "administration/products/<int:product_id>/images/<int:image_id>/edit/",
        views.edit_product_image,
        name="edit_product_image",
    ),
    path(
        "administration/products/<int:product_id>/variants/add/",
        views.add_product_variant,
        name="add_product_variant",
    ),
    path(
        "administration/products/<int:product_id>/variants/<int:variant_id>/edit/",
        views.edit_product_variant,
        name="edit_product_variant",
    ),
        
]