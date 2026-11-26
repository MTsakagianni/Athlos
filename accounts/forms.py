from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User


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
            has_errors = self.is_bound and name in self.errors

            field.widget.attrs["class"] = (
                "form-control is-invalid" if has_errors else "form-control"
            )

            if has_errors:
                field.widget.attrs["aria-invalid"] = "true"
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
            has_errors = self.is_bound and name in self.errors

            field.widget.attrs["class"] = (
                "form-control is-invalid" if has_errors else "form-control"
            )

            if has_errors:
                field.widget.attrs["aria-invalid"] = "true"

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