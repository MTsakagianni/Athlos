from django.shortcuts import render


def index(request):
    """Display the ATHLOS home page."""
    return render(request, "home/index.html")