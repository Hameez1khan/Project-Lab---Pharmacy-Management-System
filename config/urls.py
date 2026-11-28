from django.urls import path
from core import views

urlpatterns = [path("", views.home, name="home"), path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"), path("language/", views.language_view, name="language"),
    path("settings/", views.settings_view, name="settings"), path("users/", views.users_view, name="users"),
    path("api/session/", views.session_view, name="session")]
