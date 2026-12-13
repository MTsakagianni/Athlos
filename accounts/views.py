import re
from django.contrib import messages
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Case, Max, Prefetch, Q, Value, When
from django.db.models.deletion import ProtectedError
from django.urls import reverse
from django.shortcuts import get_object_or_404, redirect, render
from django.http import JsonResponse

from shop.forms import (
    BrandForm, CategoryForm, ProductForm, ProductImageForm, ProductVariantForm,
    VariantTypeForm, VariantMainPhotoForm,
)
from shop.models import Brand, Category, Product, ProductImage, ProductVariant, VariantType

from .administration import (
    BrandFilters, CategoryFilters, ProductFilters, UserFilters, VariantTypeFilters,
    product_list_url, render_editor, render_table, table_context,
)
from .decorators import catalogue_required, coach_required, owner_required, role_required
from .forms import (
    AccountProfileForm,
    AdminUserCreateForm,
    AdminUserEditForm,
    RegistrationForm,
    AccountPasswordChangeForm,
    ChallengeRecommendationForm
)
from .roles import account_role, assign_role, can_manage_catalogue, can_manage_users

from home.models import ChallengeProgress, CoachQuestion, ChallengeRecommendation
from home.views import ATHLOS_CHALLENGES

from cart.models import Order
from shop.models import Favourite, ProductImage, ProductView

from django.utils import timezone
from django.views.decorators.http import require_POST


def register(request):
    """Create a regular user account and assign the User group."""
    if request.user.is_authenticated:
        return redirect("home:index")

    if request.method == "POST":
        form = RegistrationForm(request.POST)

        if form.is_valid():
            with transaction.atomic():
                user = form.save()
                assign_role(user, "User")

            return redirect("home:index")
    else:
        form = RegistrationForm()

    return render(request, "accounts/register.html", {"form": form})

@login_required
def account_overview(request):
    recent_orders = (
        Order.objects.filter(user=request.user)
        .order_by("-created_at", "-pk")[:3]
    )

    recent_views = (
        ProductView.objects.filter(user=request.user, product__is_active=True)
        .select_related("product")
        .prefetch_related(
            Prefetch(
                "product__images",
                queryset=ProductImage.objects.filter(variant__isnull=True).exclude(image=""),
                to_attr="overview_images",
            ),
            Prefetch(
                "product__variants",
                queryset=ProductVariant.objects.filter(is_active=True)
                .exclude(image="")
                .order_by("pk"),
                to_attr="overview_variants_with_image",
            ),
        )
        .order_by("-viewed_at", "-pk")[:4]
    )


    return render(request, "accounts/overview.html", {
        "recent_orders": recent_orders,
        "recent_views": recent_views,
    })

@login_required
def account_my_athlos(request):
    challenge_titles = [title for title, _ in ATHLOS_CHALLENGES]
    total = len(challenge_titles)

    completed_stops = set(
        ChallengeProgress.objects.filter(
            user=request.user,
            is_completed=True,
            stop_number__range=(1, total),
        ).values_list("stop_number", flat=True)
    )
    challenge_groups = []
    for number, (title, section) in enumerate(ATHLOS_CHALLENGES, start=1):
        if section:
            challenge_groups.append({"title": section, "markers": []})

        challenge_groups[-1]["markers"].append({
            "title": title,
            "completed": number in completed_stops,
        })

    unread_reply = (
        CoachQuestion.objects.filter(
            member=request.user,
            replied_at__isnull=False,
            reply_read_at__isnull=True,
            challenge_title__in=challenge_titles,
        )
        .order_by("-replied_at", "-pk")
        .first()
    )

    return render(request, "accounts/my_athlos.html", {
        "completed_count": len(completed_stops),
        "challenge_count": total,
        "challenge_groups": challenge_groups,
        "unread_reply": unread_reply,
    })

@login_required
@require_POST
def open_my_athlos_reply(request, question_id):
    question = get_object_or_404(
        CoachQuestion,
        pk=question_id,
        member=request.user,
        replied_at__isnull=False,
    )

    CoachQuestion.objects.filter(
        pk=question.pk,
        reply_read_at__isnull=True,
    ).update(reply_read_at=timezone.now())

    return redirect(f"{reverse('home:my_athlos')}#coach-question-{question.pk}")

@login_required
def profile(request):
    """Allow the signed-in user to update their own details."""
    if request.method == "POST":
        form = AccountProfileForm(request.POST, instance=request.user)

        if form.is_valid():
            form.save()
            messages.success(request, "Your details have been updated.")
            return redirect("accounts:profile")
    else:
        form = AccountProfileForm(instance=request.user)

    return render(request, "accounts/profile.html", {
        "form": form,
        "password_form": AccountPasswordChangeForm(request.user),
    })

@login_required
def change_password(request):
    profile_url = f"{reverse('accounts:profile')}#account-security"

    if request.method != "POST":
        return redirect(profile_url)

    password_form = AccountPasswordChangeForm(request.user, request.POST)

    if password_form.is_valid():
        user = password_form.save()
        update_session_auth_hash(request, user)
        messages.success(request, "Your password has been updated.")
        return redirect(profile_url)

    return render(request, "accounts/profile.html", {
        "form": AccountProfileForm(instance=request.user),
        "password_form": password_form,
        "password_open": True,
    })

@catalogue_required
def administration(request):
    """Display the in-site administration landing page."""
    return render(request, "accounts/administration.html")

@catalogue_required
def manage_products(request):
    products = Product.objects.select_related("brand", "category").order_by("name", "pk")
    return render_table(
        request, "manage_products", products, ProductFilters,
        ("name", "sku", "variants__sku", "description", "brand__name", "category__name"),
        "Manage Products", "Search", ("accounts:add_product", "Add Product"),
    )

@role_required(can_manage_catalogue, redirect_denied_page=False)
def product_suggestions(request):
    filters = ProductFilters(request.GET)
    if not filters.is_valid() or len(filters.cleaned_data["q"]) < 2:
        return JsonResponse({"suggestions": []})

    term = filters.cleaned_data["q"]
    products = filters.apply(Product.objects.all(), ("name",))

    rank = Case(
        When(name__iexact=term, then=Value(0)),
        When(name__istartswith=term, then=Value(1)),
        When(name__iregex=rf"\b{re.escape(term)}", then=Value(2)),
        default=Value(3),
    )

    names = (
        products.alias(suggestion_rank=rank)
        .order_by("suggestion_rank", "name")
        .values_list("name", flat=True)
        .distinct()[:8]
    )
    return JsonResponse({"suggestions": list(names)})


@catalogue_required
def manage_categories(request):
    categories = Category.objects.select_related("parent").order_by("name", "pk")
    context = table_context(
        request,
        categories,
        CategoryFilters,
        ("name", "slug", "parent__name"),
        "Search by category name",
    )
    
    context["title"] = "Manage Categories"
    context["add_url"] = "accounts:add_category"
    context["add_label"] = "Add Category"

    return render(request, "accounts/manage_categories.html", context)

@role_required(can_manage_catalogue, redirect_denied_page=False)
def category_suggestions(request):
    term = request.GET.get("q", "").strip()
    if not 2 <= len(term) <= 200:
        return JsonResponse({"suggestions": []})

    categories = Category.objects.order_by("name", "pk")
    filters = CategoryFilters(request.GET)
    matches = filters.apply(categories, ("name",))

    return JsonResponse({
        "suggestions": list(matches.values_list("name", flat=True)[:8]),
    })

@role_required(can_manage_users, redirect_denied_page=False)
def user_suggestions(request):
    term = request.GET.get("q", "").strip()
    if not 2 <= len(term) <= 200:
        return JsonResponse({"suggestions": []})

    users = get_user_model().objects.order_by("username", "pk")
    filters = UserFilters(request.GET)
    matches = filters.apply(
        users, ("username", "email", "first_name", "last_name")
    )

    return JsonResponse({
        "suggestions": list(matches.values_list("username", flat=True)[:8]),
    })


@owner_required
def manage_users(request):
    users = get_user_model().objects.prefetch_related("groups").order_by("username", "pk")
    context = table_context(
        request, users, UserFilters, ("username", "email", "first_name", "last_name"),
        "Search",
    )
    context["filters"].fields["q"].widget.attrs["placeholder"] = "Username, name or email"
    for account in context["page_obj"]:
        account.role_label = account_role(account)
        account.can_edit = can_edit_account(request.user, account, account.role_label)
        account.can_delete = account.can_edit    
        account.can_edit = account.can_edit and account.role_label != "Admin"
    context.update(
        title="Manage Users", add_url="accounts:add_user", add_label="Add User",
    )
    return render(request, "accounts/manage_users.html", context)


def can_edit_account(actor, account, role):
    if actor.pk == account.pk or account.is_staff or account.is_superuser:
        return False
    return role != "Owner"


@owner_required
def add_user(request):
    form = AdminUserCreateForm(
        request.POST if request.method == "POST" else None,
        
    )
    if form.is_valid():
        with transaction.atomic():
            account = form.save()
            assign_role(account, form.cleaned_data["role"])
        return redirect("accounts:manage_users")

    return render_editor(
        request, "add_user", "Add User", "accounts:manage_users",
        "Back to users", submit_label="Create account", form=form,
    )


@owner_required
@transaction.atomic
def edit_user(request, user_id):
    accounts = get_user_model().objects
    if request.method == "POST":
        accounts = accounts.select_for_update()
    account = get_object_or_404(accounts, pk=user_id)
    if not can_edit_account(request.user, account, account_role(account)):
        raise PermissionDenied

    form = AdminUserEditForm(
        request.POST if request.method == "POST" else None,
        instance=account,
    )
    if form.is_valid():
        assign_role(form.save(), form.cleaned_data["role"])
        return redirect("accounts:manage_users")

    return render_editor(
        request, "edit_user", "Edit User", "accounts:manage_users",
        "Back to users", account=account, form=form,
    )


@owner_required
@transaction.atomic
def delete_user(request, user_id):
    accounts = get_user_model().objects
    if request.method == "POST":
        accounts = accounts.select_for_update()
    account = get_object_or_404(accounts, pk=user_id)
    role = account_role(account)
    if not can_edit_account(request.user, account, role):
        raise PermissionDenied
      

    if request.method == "POST":
        account.delete()
        return redirect("accounts:manage_users")

    return render(
        request,
        "accounts/delete_user.html",
        {"account": account},
    )

@catalogue_required
def manage_brands(request):
    return render_table(
        request, "manage_brands", Brand.objects.order_by("name", "pk"),
        BrandFilters, ("name",),
        "Manage Brands", "Search by brand name", ("accounts:add_brand", "Add Brand"),
    )

@role_required(can_manage_catalogue, redirect_denied_page=False)
def brand_suggestions(request):
    term = request.GET.get("q", "").strip()
    if not 2 <= len(term) <= 200:
        return JsonResponse({"suggestions": []})

    brands = Brand.objects.order_by("name", "pk")
    filters = BrandFilters(request.GET)
    matches = filters.apply(brands, ("name",))

    return JsonResponse({
        "suggestions": list(matches.values_list("name", flat=True)[:8]),
    })

@role_required(can_manage_catalogue, redirect_denied_page=False)
def variant_type_suggestions(request):
    term = request.GET.get("q", "").strip()
    if not 2 <= len(term) <= 200:
        return JsonResponse({"suggestions": []})

    variant_types = VariantType.objects.order_by("name", "pk")
    filters = VariantTypeFilters(request.GET)
    matches = filters.apply(variant_types, ("name",))

    return JsonResponse({
        "suggestions": list(matches.values_list("name", flat=True)[:8]),
    })


@catalogue_required
def manage_variant_types(request):
    return render_table(
        request, "manage_variant_types", VariantType.objects.all(),
        VariantTypeFilters, ("name",),
        "Manage Variant Types", "Search by type name", ("accounts:add_variant_type", "Add Variant Type"),
    )


@catalogue_required
def add_variant_type(request):
    form = VariantTypeForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        form.save()
        return redirect("accounts:manage_variant_types")
    return render_editor(
        request, "add_variant_type", "Add Variant Type", "accounts:manage_variant_types",
        "Back to variant types", submit_label="Save variant type", form=form,
    )


@catalogue_required
def edit_variant_type(request, type_id):
    variant_type = get_object_or_404(VariantType, pk=type_id)
    form = VariantTypeForm(
        request.POST if request.method == "POST" else None, instance=variant_type,
    )
    if form.is_valid():
        form.save()
        return redirect("accounts:manage_variant_types")
    return render_editor(
        request, "edit_variant_type", "Edit Variant Type", "accounts:manage_variant_types",
        "Back to variant types", form=form,
    )


@catalogue_required
def delete_variant_type(request, type_id):
    variant_type = get_object_or_404(VariantType, pk=type_id)
    blocked = variant_type.slug in VariantType.BuiltIn.values or variant_type.products.exists()
    if request.method == "POST" and not blocked:
        try:
            variant_type.delete()
        except ProtectedError:
            blocked = True
        else:
            return redirect("accounts:manage_variant_types")
    return render(request, "accounts/delete_variant_type.html", {
        "variant_type": variant_type, "blocked": blocked,
    })


@catalogue_required
def manage_product_variants(request):
    product_id = request.GET.get("product", "")
    if product_id.isascii() and product_id.isdecimal() and len(product_id) <= 18:
        return redirect("accounts:edit_product", product_id=int(product_id))
    return redirect("accounts:manage_products")


@catalogue_required
def add_brand(request):
    if request.method == "POST":
        form = BrandForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("accounts:manage_brands")
    else:
        form = BrandForm()

    return render_editor(
        request, "add_brand", "Add Brand", "accounts:manage_brands",
        "Back to brands", submit_label="Save brand", form=form,
    )

@catalogue_required
def edit_brand(request, brand_id):
    brand = get_object_or_404(Brand, pk=brand_id)

    if request.method == "POST":
        form = BrandForm(request.POST, instance=brand)
        if form.is_valid():
            form.save()
            return redirect("accounts:manage_brands")
    else:
        form = BrandForm(instance=brand)

    return render_editor(
        request, "edit_brand", "Edit Brand", "accounts:manage_brands",
        "Back to brands", form=form,
    )

@catalogue_required
def delete_brand(request, brand_id):
    brand = get_object_or_404(Brand, pk=brand_id)
    has_products = Product.objects.filter(brand=brand).exists()

    if request.method == "POST" and not has_products:
        try:
            brand.delete()
        except ProtectedError:
            has_products = True
        else:
            return redirect("accounts:manage_brands")

    return render(
        request,
        "accounts/delete_brand.html",
        {"brand": brand, "has_products": has_products},
    )

@catalogue_required
def add_category(request):
    if request.method == "POST":
        form = CategoryForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("accounts:manage_categories")
    else:
        form = CategoryForm()

    return render_editor(
        request, "add_category", "Add Category", "accounts:manage_categories",
        "Back to categories", submit_label="Save category", form=form,
    )

@catalogue_required
def edit_category(request, category_id):
    category = get_object_or_404(Category, pk=category_id)

    if request.method == "POST":
        form = CategoryForm(request.POST, instance=category)
        if form.is_valid():
            form.save()
            return redirect("accounts:manage_categories")
    else:
        form = CategoryForm(instance=category)

    return render_editor(
        request, "edit_category", "Edit Category", "accounts:manage_categories",
        "Back to categories", form=form,
    )

@catalogue_required
def delete_category(request, category_id):
    category = get_object_or_404(Category, pk=category_id)

    has_products = category.products.exists()
    has_subcategories = Category.objects.filter(parent=category).exists()

    if request.method == "POST" and not has_products and not has_subcategories:
        try:
            category.delete()
        except ProtectedError:
            has_products = category.products.exists()
            has_subcategories = category.subcategories.exists()
        else:
            return redirect("accounts:manage_categories")

    return render(
        request,
        "accounts/delete_category.html",
        {
            "category": category,
            "has_products": has_products,
            "has_subcategories": has_subcategories,
        },
    )

def query_suffix(request):
    query = product_list_url(request).partition("?")[2]
    return f"?{query}" if query else ""


@catalogue_required
def add_product(request):
    if request.method == "POST":
        form = ProductForm(request.POST)
        image_form = ProductImageForm(request.POST, request.FILES)

        product_is_valid = form.is_valid()
        image_is_valid = image_form.is_valid()

        if product_is_valid and image_is_valid:
            with transaction.atomic():
                product = form.save()
                product_image = image_form.save(commit=False)
                product_image.product = product
                product_image.save()

            return redirect(product_list_url(request))
    else:
        form = ProductForm()
        image_form = ProductImageForm()

    return render_editor(
        request, "add_product", "Add Product", "accounts:manage_products",
        "Back to products", back_href=product_list_url(request), image_form=image_form, uploads=True, submit_label="Save product", form=form,
    )

@catalogue_required
def edit_product(request, product_id):
    product = get_object_or_404(Product, pk=product_id)

    if request.method == "POST":
        form = ProductForm(request.POST, instance=product)
        if form.is_valid():
            form.save()
            return redirect(product_list_url(request))
    else:
        form = ProductForm(instance=product)

        list_query = query_suffix(request)
    gallery_photos = []
    gallery_paths = set()

    for number, photo in enumerate(product.images.all(), start=1):
        if not photo.image:
            continue

        gallery_paths.add(photo.image.name)
        gallery_photos.append({
            "applies_to": photo.variant.name if photo.variant_id else (
                "All colours"
                if product.variant_type_id == Product.VariantType.COLOUR
                else "All options"
            ),
            "url": photo.image.url,
            "alt": photo.alt_text or product.name,
            "label": f"Edit image {number}",
            "edit_href": reverse(
                "accounts:edit_product_image",
                args=[product.pk, photo.pk],
            ) + list_query,
        })

    for variant in product.variants.all():
        if not variant.image:
            continue

        variant_path = variant.image.name
        gallery_path = variant_path.replace("products/variants/", "products/", 1)

        if variant_path in gallery_paths or gallery_path in gallery_paths:
            continue

        gallery_paths.add(variant_path)
        gallery_photos.append({
            "applies_to": f"{variant.name} · Main photo",
            "url": variant.image.url,
            "alt": variant.alt_text or f"{product.name} — {variant.name}",
            "label": f"Edit {variant.name}",
            "edit_href": reverse(
                "accounts:edit_variant_main_photo",
                args=[product.pk, variant.pk],
            ) + list_query,
        })

    return render_editor(
        request, "edit_product", "Edit Product", "accounts:manage_products",
        "Back to products",
        back_href=product_list_url(request),
        product=product,
        form=form,
        list_query=list_query,
        gallery_photos=gallery_photos,
    )

@catalogue_required
def edit_product_image(request, product_id, image_id=None):
    product = get_object_or_404(Product, pk=product_id)
    adding = image_id is None
    photo = ProductImage(product=product) if adding else get_object_or_404(
        product.images.all(), pk=image_id,
    )

    if request.method == "POST":
        image_form = ProductImageForm(
            request.POST, request.FILES, instance=photo
        )
        if image_form.is_valid():
            with transaction.atomic():
                if adding:
                    Product.objects.select_for_update().get(pk=product.pk)
                    last_position = product.images.aggregate(last=Max("position"))["last"]
                    photo.position = 0 if last_position is None else last_position + 1
                image_form.save()
            return redirect(reverse("accounts:edit_product", args=[product.pk]) + query_suffix(request))
    else:
        image_form = ProductImageForm(instance=photo)

    return render_editor(
        request, "edit_product_image", "Add Photo" if adding else "Edit Photo",
        back_label="Back to product", uploads=True, submit_label="Save photo",
        image_form=image_form, product=product, list_query=query_suffix(request),
    )

@catalogue_required
def delete_product_image(request, product_id, image_id):
    product = get_object_or_404(Product, pk=product_id)
    photo = get_object_or_404(
        product.images.select_related("variant"), pk=image_id
    )
    list_query = query_suffix(request)
    product_href = (
        reverse("accounts:edit_product", args=[product.pk]) + list_query
    )

    if request.method == "POST":
        photo.delete()
        return redirect(product_href)

    edit_href = reverse(
        "accounts:edit_product_image", args=[product.pk, photo.pk]
    ) + list_query
    return render(request, "accounts/delete_product_image.html", {
        "product": product,
        "photo": photo,
        "back_href": edit_href,
    })

@catalogue_required
def edit_variant_main_photo(request, product_id, variant_id):
    product = get_object_or_404(Product, pk=product_id)
    variant = get_object_or_404(product.variants.all(), pk=variant_id)
    list_query = query_suffix(request)
    product_href = reverse("accounts:edit_product", args=[product.pk]) + list_query

    if request.method == "POST":
        image_form = VariantMainPhotoForm(
            request.POST, request.FILES, instance=variant
        )
        if image_form.is_valid():
            image_form.save()
            return redirect(product_href)
    else:
        image_form = VariantMainPhotoForm(instance=variant)

    return render_editor(
        request, "edit_product_image", "Edit Photo",
        back_label="Back to product",
        back_href=product_href,
        uploads=True,
        submit_label="Save photo",
        image_form=image_form,
        product=product,
        list_query=list_query,
        is_variant_main_photo=True,
    )

@catalogue_required
def add_product_variant(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    variant = ProductVariant(product=product)

    if request.method == "POST":
        form = ProductVariantForm(request.POST, request.FILES, instance=variant)
        if form.is_valid():
            form.save()
            return redirect(reverse("accounts:edit_product", args=[product.pk]) + query_suffix(request))
    else:
        form = ProductVariantForm(instance=variant)

    return render_editor(
        request, "add_product_variant", "Add Variant",
        back_label="Back to product", uploads=True, submit_label="Save variant",
        form=form, product=product, list_query=query_suffix(request),
    )

@catalogue_required
def edit_product_variant(request, product_id, variant_id):
    product = get_object_or_404(Product, pk=product_id)
    variant = get_object_or_404(product.variants.all(), pk=variant_id)

    if request.method == "POST":
        if request.POST.get("action") == "delete_variant":
            try:
                variant.delete()
            except ProtectedError:
                messages.error(
                    request,
                    "This variant is in use. You can deactivate it instead.",
                )
                return redirect(
                    reverse(
                        "accounts:edit_product_variant",
                        args=[product.pk, variant_id],
                    ) + query_suffix(request)
                )

            return redirect(
                reverse("accounts:edit_product", args=[product.pk])
                + query_suffix(request)
            )

        form = ProductVariantForm(request.POST, request.FILES, instance=variant)
        if form.is_valid():
            form.save()
            return redirect(reverse("accounts:edit_product", args=[product.pk]) + query_suffix(request))
    else:
        form = ProductVariantForm(instance=variant)

    return render_editor(
        request, "add_product_variant", "Edit Variant",
        back_label="Back to product", uploads=True, submit_label="Save variant",
        form=form, product=product, list_query=query_suffix(request),
    )

@catalogue_required
def delete_product(request, product_id):
    product = get_object_or_404(Product, pk=product_id)

    if request.method == "POST":
        product.delete()
        return redirect(product_list_url(request))

    return render(
        request,
        "accounts/delete_product.html",
        {"product": product, "back_href": product_list_url(request)},
    )

@coach_required
def coach_dashboard(request):
    questions = CoachQuestion.objects.filter(
        coach=request.user,
    ).select_related("member")

    awaiting = questions.filter(replied_at__isnull=True)
    answered = questions.filter(replied_at__isnull=False)
    show_answered = request.GET.get("status") == "answered"

    return render(request, "accounts/coach_dashboard.html", {
        "coach_questions": answered if show_answered else awaiting,
        "show_answered": show_answered,
        "awaiting_count": awaiting.count(),
        "answered_count": answered.count(),
    })

@coach_required
@require_POST
def reply_to_coach_question(request, question_id):
    question = get_object_or_404(
        CoachQuestion,
        pk=question_id,
        coach=request.user,
    )
    reply = request.POST.get("reply", "").strip()

    if not 1 <= len(reply) <= 1000:
        messages.error(request, "Write a reply of up to 1,000 characters.")
        return redirect("accounts:coach_dashboard")

    # Reject a second reply if two requests arrive for the same question.
    updated = CoachQuestion.objects.filter(
        pk=question.pk,
        replied_at__isnull=True,
    ).update(reply=reply, replied_at=timezone.now())

    if updated:
        messages.success(request, "Reply sent.")
    else:
        messages.info(request, "This message has already been answered.")

    return redirect(f"{reverse('accounts:coach_dashboard')}?status=answered")

@coach_required
def coach_recommendations(request):
    challenge_choices = list(enumerate(
        (title for title, _ in ATHLOS_CHALLENGES),
        start=1,
    ))
    valid_stops = {str(number): number for number, _ in challenge_choices}
    selected_stop = valid_stops.get(request.GET.get("stop"), 1)

    existing = ChallengeRecommendation.objects.filter(
        stop_number=selected_stop,
    ).first()
    initial = {"stop_number": selected_stop}
    if existing is not None:
        initial.update({
            "products": existing.products.values_list("pk", flat=True),
            "note": existing.note,
        })

    form = ChallengeRecommendationForm(
        request.POST if request.method == "POST" else None,
        challenges=ATHLOS_CHALLENGES,
        initial=initial,
    )

    if request.method == "POST" and form.is_valid():
        selected_stop = form.cleaned_data["stop_number"]
        # Publish the note and its product selection together.
        with transaction.atomic():
            recommendation, _ = ChallengeRecommendation.objects.update_or_create(
                stop_number=selected_stop,
                defaults={
                    "coach": request.user,
                    "note": form.cleaned_data["note"],
                },
            )
            recommendation.products.set(form.cleaned_data["products"])

        messages.success(request, "Recommendations published.")
        return redirect(f"{reverse('accounts:coach_recommendations')}?stop={selected_stop}")

    product_details = {}
    product_categories = {}

    products = form.fields["products"].queryset.select_related(
        "category__parent",
    ).prefetch_related("images", "variants")

    for product in products:
        category = product.category
        group = category.parent or category
        product_categories[group.pk] = group.name

        photo = next(
            (image.image for image in product.images.all()
             if image.variant_id is None and image.image),
            None,
        )
        if photo is None:
            photo = next(
                (variant.image for variant in product.variants.all()
                 if variant.is_active and variant.image),
                None,
            )

        product_details[str(product.pk)] = {
            "category_id": str(group.pk),
            "image_url": photo.url if photo else "",
            "name": product.name,
        }

    return render(request, "accounts/coach_recommendations.html", {
        "form": form,
        "challenge_choices": challenge_choices,
        "selected_stop": selected_stop,
        "product_details": product_details,
        "product_categories": sorted(
            product_categories.items(),
            key=lambda category: category[1].casefold(),
        ),
    })
