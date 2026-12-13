from django.urls import path

from . import views

app_name = "home"

urlpatterns = [
    path("", views.index, name="index"),
    path("my-athlos/", views.my_athlos, name="my_athlos"),
    path(
        "my-athlos/<int:stop_number>/ask-coach/",
        views.ask_coach,
        name="ask_coach",
    ),
    path("about/", views.about, name="about"),
    path("contact/", views.contact, name="contact"),
    path("my-athlos/progress/", views.save_challenge_progress, name="save_challenge_progress"),
    path(
        "my-athlos/coach-video/<int:question_id>/",
        views.coach_question_video,
        name="coach_question_video",
    ),
]