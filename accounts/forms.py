from django import forms
from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordChangeForm,
    UserCreationForm,
)
from django.contrib.auth.models import User

from .roles import COACH_AND_CATALOGUE, account_role

from shop.models import Product


class ShopPasswordValidator:
    """Require letters, numbers and a special character."""

    def validate(self, password, user=None):
        errors = []

        if not any(character.isalpha() for character in password):
            errors.append("Include at least one letter.")

        if not any(character.isdigit() for character in password):
            errors.append("Include at least one number.")

        if not any(
            not character.isalnum() and not character.isspace()
            for character in password
        ):
            errors.append("Include at least one special character.")

        if errors:
            raise forms.ValidationError(errors)

    def get_help_text(self):
        return (
            "Include at least one letter, one number "
            "and one special character, e.g. ! @ # $."
        )


class RegistrationForm(UserCreationForm):
    """Register a user with contact details and a validated password."""

    first_name = forms.CharField(max_length=150, label="First name")
    last_name = forms.CharField(max_length=150, label="Last name")
    email = forms.EmailField(label="Email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["username"].help_text = (
            "Up to 150 characters. Use letters, numbers or @ . + - _"
        )
        self.fields["password1"].help_text = ""
        self.fields["password2"].help_text = ""

        for name, field in self.fields.items():
            field.widget.attrs["class"] = "form-control"
    class Meta:
        model = User
        fields = (
            "first_name",
            "last_name",
            "username",
            "email",
            "password1",
            "password2",
        )

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()

        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "An account with this email already exists."
            )

        return email

class LoginForm(AuthenticationForm):
    """Authenticate an existing user."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"

        self.fields["username"].widget.attrs["autocomplete"] = "username"
        self.fields["password"].widget.attrs["autocomplete"] = "current-password"

class ProfileForm(forms.ModelForm):
    """Allow users to update their own contact details."""

    first_name = forms.CharField(max_length=150, label="First name")
    last_name = forms.CharField(max_length=150, label="Last name")
    email = forms.EmailField(label="Email")

    class Meta:
        model = User
        fields = ("first_name", "last_name", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for name, field in self.fields.items():
            field.widget.attrs["class"] = "form-control"

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()

        existing_users = User.objects.filter(
            email__iexact=email
        ).exclude(pk=self.instance.pk)

        if existing_users.exists():
            raise forms.ValidationError(
                "An account with this email already exists."
            )

        return email

class AccountProfileForm(ProfileForm):
    class Meta(ProfileForm.Meta):
        fields = ("first_name", "last_name", "email", "username")

class AccountPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["old_password"].label = "Current password"
        self.fields["new_password2"].label = "Confirm new password"

        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"

def user_role_field():
    choices = [
        ("User", "Customer"),
        ("Coach", "Coach"),
        ("Catalogue Manager", "Catalogue Manager"),
        (COACH_AND_CATALOGUE, COACH_AND_CATALOGUE),
    ]
    return forms.ChoiceField(label="Role", choices=choices, initial="User")

class AdminUserCreateForm(RegistrationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["role"] = user_role_field()


class AdminUserEditForm(ProfileForm):
    class Meta(ProfileForm.Meta):
        fields = [*ProfileForm.Meta.fields, "is_active"]

    def __init__(self, *args, allow_admin=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["role"] = user_role_field()
        self.initial["role"] = account_role(self.instance)
        self.fields["is_active"] = forms.TypedChoiceField(
            label="Status",
            choices=[("active", "Active"), ("inactive", "Inactive")],
            coerce=lambda value: value == "active",
        )
        self.initial["is_active"] = "active" if self.instance.is_active else "inactive"

class ChallengeRecommendationForm(forms.Form):
    stop_number = forms.TypedChoiceField(label="Challenge", coerce=int)
    products = forms.ModelMultipleChoiceField(
        label="Products",
        queryset=Product.objects.none(),
        widget=forms.CheckboxSelectMultiple,
    )
    note = forms.CharField(
        label="Coach’s note",
        max_length=400,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3, "class": "form-control"}),
    )


    def __init__(self, *args, challenges, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["stop_number"].choices = [
            (number, title)
            for number, (title, _) in enumerate(challenges, start=1)
        ]
        self.fields["products"].queryset = Product.objects.filter(
            is_active=True,
        ).order_by("name", "pk")

    def clean_products(self):
        products = self.cleaned_data["products"]
        if not 1 <= len(products) <= 3:
            raise forms.ValidationError("Choose between one and three products.")
        return products
