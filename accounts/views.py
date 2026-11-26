from django.shortcuts import redirect, render

from .forms import ProfileForm, RegistrationForm
from django.contrib.auth.decorators import login_required
from django.contrib import messages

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

@login_required
def profile(request):
    """Allow the signed-in user to update their own details."""
    if request.method == "POST":
        form = ProfileForm(request.POST, instance=request.user)

        if form.is_valid():
            form.save()
            messages.success(request, "Your details have been updated.")
            return redirect("accounts:profile")
    else:
        form = ProfileForm(instance=request.user)

    return render(request, "accounts/profile.html", {"form": form})