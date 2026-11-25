from django import forms

from .models import Brand


class ProductFilterForm(forms.Form):
    q = forms.CharField(
        required=False,
        label="Search by product name or brand",
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Try shaker or ATHLOS",
                "type": "search",
                "aria-describedby": "search-scope",
            }
        ),
    )

    brand = forms.ModelChoiceField(
        queryset=Brand.objects.all(),
        required=False,
        empty_label="All brands",
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    min_price = forms.IntegerField(
        required=False,
        min_value=0,
        max_value=100000000,
        label="Minimum price in euros",
        widget=forms.NumberInput(
            attrs={
                "class": "form-control",
                "step": "1",
                "inputmode": "numeric",
                "placeholder": "0",
            }
        ),
    )

    max_price = forms.IntegerField(
        required=False,
        min_value=0,
        max_value=100000000,
        label="Maximum price in euros",
        widget=forms.NumberInput(
            attrs={
                "class": "form-control",
                "step": "1",
                "inputmode": "numeric",
            }
        ),
    )

    def clean(self):
        cleaned_data = super().clean()
        min_price = cleaned_data.get("min_price")
        max_price = cleaned_data.get("max_price")

        if (
            min_price is not None
            and max_price is not None
            and min_price > max_price
        ):
            raise forms.ValidationError(
                "Minimum price cannot exceed maximum price."
            )

        return cleaned_data