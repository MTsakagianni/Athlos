from django.shortcuts import redirect, render

from .forms import RegistrationForm


def register(request):
    """Display the registration form and create valid user accounts."""
    if request.user.is_authenticated:
        return redirect("home:index")

    if request.method == "POST":
        form = RegistrationForm(request.POST)

        if form.is_valid():
            form.save()
            return redirect("home:index")
    else:
        form = RegistrationForm()

    return render(request, "accounts/register.html", {"form": form})