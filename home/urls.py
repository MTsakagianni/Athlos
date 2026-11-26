from django.urls import path
from django.views.generic import TemplateView

from . import views

app_name = "home"

urlpatterns = [
    path("", views.index, name="index"),
    path("my-athlos/", TemplateView.as_view(template_name="home/my_athlos.html"), name="my_athlos"),
]