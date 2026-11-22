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