from decimal import Decimal

from django import forms


class AddToCartForm(forms.Form):
    quantity = forms.IntegerField(
        min_value=1,
        max_value=99,
        initial=1,
        label="Quantity",
        widget=forms.NumberInput(
            attrs={
                "class": "form-control",
                "min": 1,
                "max": 99,
            }
        ),
    )
    variant_sku = forms.CharField(
        required=False,
        max_length=50,
        widget=forms.HiddenInput(),
    )


class CheckoutDeliveryForm(forms.Form):
    DELIVERY_CHOICES = [
        ("standard", "Standard delivery"),
        ("express", "Express delivery"),
        ("locker", "Locker pickup"),
    ]
    DELIVERY_FEES = {
        "standard": Decimal("0.00"),
        "express": Decimal("4.90"),
        "locker": Decimal("0.00"),
    }

    required_css_class = "checkout-required"

    first_name = forms.CharField(label="First name", max_length=75)
    last_name = forms.CharField(label="Last name", max_length=75)
    company = forms.CharField(label="Company (optional)", max_length=150, required=False)
    tax_id = forms.CharField(label="Tax ID (optional)", max_length=30, required=False)
    email = forms.EmailField(label="Email")
    phone = forms.CharField(label="Phone number", max_length=30)

    country = forms.ChoiceField(
        label="Country",
        choices=[("GR", "Greece")],
        initial="GR",
        disabled=True
    )
    shipping_address = forms.CharField(label="Street and number", max_length=200)
    shipping_city = forms.CharField(label="City", max_length=100)
    region = forms.CharField(label="Region (optional)", max_length=100, required=False)
    shipping_postal_code = forms.CharField(label="Postal code", max_length=12)

    delivery_method = forms.ChoiceField(
        label="Delivery method",
        choices=DELIVERY_CHOICES,
        initial="standard",
        widget=forms.RadioSelect,
        error_messages={"required": "Choose a delivery method."},
    )
    locker_location = forms.ChoiceField(
        label="Pickup locker",
        required=False,
        choices=[
            ("", "Select a pickup locker"),
            ("athens-centre", "Athens Centre — Demo Locker"),
            ("marousi", "Marousi — Demo Locker"),
            ("piraeus", "Piraeus — Demo Locker"),
        ],
    )

    different_billing_address = forms.BooleanField(
        label="Use a different billing address",
        required=False,
    )
    billing_first_name = forms.CharField(
        label="First name", max_length=75, required=False,
    )
    billing_last_name = forms.CharField(
        label="Last name", max_length=75, required=False,
    )
    billing_company = forms.CharField(
        label="Company (optional)", max_length=150, required=False,
    )
    billing_tax_id = forms.CharField(
        label="Tax ID (optional)", max_length=30, required=False,
    )
    billing_country = forms.ChoiceField(
        label="Country",
        choices=[("GR", "Greece")],
        initial="GR",
        disabled=True,
        required=False,
    )
    billing_address = forms.CharField(
        label="Street and number", max_length=200, required=False,
    )
    billing_city = forms.CharField(
        label="City", max_length=100, required=False,
    )
    billing_region = forms.CharField(
        label="Region (optional)", max_length=100, required=False,
    )
    billing_postal_code = forms.CharField(
        label="Postal code", max_length=12, required=False,
    )


    payment_method = forms.ChoiceField(
        label="Payment method",
        choices=[
            ("card", "Card"),
            ("iris", "IRIS"),
            ("cash_on_delivery", "Cash on delivery"),
        ],
        widget=forms.RadioSelect,
        error_messages={"required": "Choose a payment method."},
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for name, field in self.fields.items():
            if name in {"delivery_method", "payment_method"}:
                field.widget.attrs["class"] = "form-check-input"
            elif name == "different_billing_address":
                field.widget.attrs["class"] = "form-check-input checkout-billing-toggle"
            elif isinstance(field.widget, forms.Select):
                field.widget.attrs["class"] = "form-select"
            else:
                field.widget.attrs["class"] = "form-control"

    def clean(self):
        cleaned_data = super().clean()
        required_billing_fields = (
            "billing_first_name", "billing_last_name", "billing_country",
            "billing_address", "billing_city", "billing_postal_code",
        )
        optional_billing_fields = (
            "billing_company", "billing_tax_id", "billing_region",
        )

        if cleaned_data.get("different_billing_address"):
            for name in required_billing_fields:
                if not cleaned_data.get(name) and name not in self.errors:
                    self.add_error(name, "This field is required.")

            cleaned_data["billing_full_name"] = " ".join(
                cleaned_data.get(name, "")
                for name in ("billing_first_name", "billing_last_name")
            ).strip()
        else:
            for name in (*required_billing_fields, *optional_billing_fields):
                cleaned_data[name] = ""
            cleaned_data["billing_full_name"] = ""

        if cleaned_data.get("delivery_method") == "locker":
            if not cleaned_data.get("locker_location"):
                self.add_error("locker_location", "Select a pickup locker.")
        else:
            cleaned_data["locker_location"] = ""

        return cleaned_data