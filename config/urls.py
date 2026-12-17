from django.urls import path

from dashboards import views

urlpatterns = [
    path("", views.home, name="home"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("patch/", views.patch, name="patch"),
    path("undo/", views.undo, name="undo"),
    path("chat/", views.chat, name="chat"),
]
