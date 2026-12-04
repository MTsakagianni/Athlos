from django import forms

from .models import Brand, Category, Product, ProductImage, ProductVariant, VariantType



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

class ProductForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["sku"].disabled = True
        self.fields["sku"].widget.attrs["placeholder"] = "Generated from the product name"
        if not self.instance.sku:
            self.fields["name"].widget.attrs["data-generate-sku"] = ""

    class Meta:
        model = Product
        fields = [
            "name",
            "sku",
            "description",
            "category",
            "brand",
            "price",
            "stock",
            "variant_type",
            "is_active",
        ]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

class ProductImageForm(forms.ModelForm):
    class Meta:
        model = ProductImage
        fields = ["image", "alt_text", "variant"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        field = self.fields["variant"]
        field.label = "Show this photo for"
        field.empty_label = "All options"
        field.queryset = ProductVariant.objects.none()
        field.label_from_instance = lambda variant: variant.name

        if self.instance.product_id:
            product = self.instance.product
            field.queryset = product.variants.all()

            if product.variant_type_id == Product.VariantType.COLOUR:
                field.empty_label = "All colours"

        if not field.queryset.exists():
            field.widget = forms.HiddenInput()

class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name", "parent"]

    def clean_parent(self):
        parent = self.cleaned_data.get("parent")

        if parent is None:
            return None

        if parent.pk == self.instance.pk:
            raise forms.ValidationError("A category cannot be its own parent.")

        if parent.parent_id is not None:
            raise forms.ValidationError("Choose a top-level category as the parent.")

        if self.instance.pk and Category.objects.filter(parent=self.instance).exists():
            raise forms.ValidationError(
                "A category with subcategories must remain a top-level category."
            )

        return parent

class BrandForm(forms.ModelForm):
    class Meta:
        model = Brand
        fields = ["name"]

class ProductVariantForm(forms.ModelForm):
    class Meta:
        model = ProductVariant
        fields = [
            "name",
            "sku",
            "stock",
            "flavour",
            "weight_grams",
            "price",
            "image",
            "alt_text",
            "is_active",
        ]

    def clean(self):
        cleaned_data = super().clean()

        if not self.instance.product_id:
            return cleaned_data

        variants = ProductVariant.objects.filter(
            product_id=self.instance.product_id
        )
        if self.instance.pk is not None:
            variants = variants.exclude(pk=self.instance.pk)

        name = cleaned_data.get("name")
        if name and variants.filter(name=name).exists():
            self.add_error("name", "This product already has a variant with that name.")

        flavour = cleaned_data.get("flavour")
        weight = cleaned_data.get("weight_grams")
        if flavour and weight is not None:
            if variants.filter(flavour=flavour, weight_grams=weight).exists():
                self.add_error(
                    "weight_grams",
                    "This product already has a variant with that flavour and weight.",
                )

        return cleaned_data


class VariantTypeForm(forms.ModelForm):
    class Meta:
        model = VariantType
        fields = ["name"]
