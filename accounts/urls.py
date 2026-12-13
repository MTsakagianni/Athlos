from django.conf import settings
from django.urls import path, reverse_lazy

from . import analytics, order_management, views

from django.contrib.auth.views import (
    LoginView,
    LogoutView,
    PasswordResetCompleteView,
    PasswordResetConfirmView,
    PasswordResetDoneView,
    PasswordResetView,
)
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
            extra_context={"password_reset_enabled": settings.DEBUG},
        ),
        name="login",
    ),
    path(
        "logout/",
        LogoutView.as_view(next_page="home:index"),
        name="logout",
    ),
    path("overview/", views.account_overview, name="overview"),
    path("my-athlos/", views.account_my_athlos, name="my_athlos"),
    path(
        "my-athlos/replies/<int:question_id>/",
        views.open_my_athlos_reply,
        name="open_my_athlos_reply",
    ),
    path("profile/", views.profile, name="profile"),
    path("profile/password/", views.change_password, name="change_password"),
    path(
        "administration/",
        views.administration,
        name="administration",
    ),
    path(
        "administration/analytics/",
        analytics.dashboard,
        name="analytics",
    ),
    path(
        "administration/analytics/data/",
        analytics.dashboard_data,
        name="analytics_data",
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
        "administration/brands/suggestions/",
        views.brand_suggestions,
        name="brand_suggestions",
    ),
    path(
        "administration/categories/suggestions/",
        views.category_suggestions,
        name="category_suggestions",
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
    path("administration/orders/", order_management.order_list, name="manage_orders"),
    path(
        "administration/orders/<int:order_id>/",
        order_management.order_detail,
        name="manage_order_detail",
    ),
    path(
        "administration/users/",
        views.manage_users,
        name="manage_users",
    ),
    path(
        "administration/users/suggestions/",
        views.user_suggestions,
        name="user_suggestions",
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
    path(
        "coach/recommendations/",
        views.coach_recommendations,
        name="coach_recommendations",
    ),
    path(
        "coach/messages/<int:question_id>/reply/",
        views.reply_to_coach_question,
        name="reply_to_coach_question",
    ),
    path("administration/variant-types/", views.manage_variant_types, name="manage_variant_types"),
    path(
        "administration/variant-types/suggestions/",
        views.variant_type_suggestions,
        name="variant_type_suggestions",
    ),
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
    path(
        "administration/products/<int:product_id>/variants/<int:variant_id>/photo/edit/",
        views.edit_variant_main_photo,
        name="edit_variant_main_photo",
    ),
        
]

# Development uses the console email backend for password reset.
if settings.DEBUG:
    urlpatterns += [
        path(
            "password-reset/",
            PasswordResetView.as_view(
                template_name="accounts/password_reset.html",
                email_template_name="accounts/password_reset_email.txt",
                subject_template_name="accounts/password_reset_subject.txt",
                success_url=reverse_lazy("accounts:password_reset_done"),
                extra_context={"stage": "request"},
            ),
            name="password_reset",
        ),
        path(
            "password-reset/sent/",
            PasswordResetDoneView.as_view(
                template_name="accounts/password_reset.html",
                extra_context={"stage": "sent"},
            ),
            name="password_reset_done",
        ),
        path(
            "password-reset/confirm/<uidb64>/<token>/",
            PasswordResetConfirmView.as_view(
                template_name="accounts/password_reset.html",
                success_url=reverse_lazy("accounts:password_reset_complete"),
                extra_context={"stage": "confirm"},
            ),
            name="password_reset_confirm",
        ),
        path(
            "password-reset/complete/",
            PasswordResetCompleteView.as_view(
                template_name="accounts/password_reset.html",
                extra_context={"stage": "complete"},
            ),
            name="password_reset_complete",
        ),
    ]
