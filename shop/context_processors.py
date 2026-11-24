from django.urls import reverse


def shopping_navigation(request):
    # Only product_list writes this value from validated catalogue filters.
    return {
        "continue_shopping_url": request.session.get(
            "last_catalogue_url", reverse("shop:product_list"),
        ),
    }
