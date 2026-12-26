from django.urls import path

from . import views

urlpatterns = [
    path("auth/register", views.RegisterView.as_view()),
    path("auth/login", views.LoginView.as_view()),
    path("auth/logout", views.LogoutView.as_view()),
    path("auth/forgot", views.ForgotView.as_view()),
    path("auth/reset", views.ResetView.as_view()),
    path("auth/verify", views.VerifyView.as_view()),
    path("auth/resend", views.ResendView.as_view()),
    path("me", views.MeView.as_view()),
    path("me/password", views.PasswordView.as_view()),
    path("me/blocks", views.BlockListView.as_view()),
    path("notifications", views.NotificationsView.as_view()),
    path("people/<str:handle>", views.PersonView.as_view()),
    path("people/<str:handle>/follow", views.FollowView.as_view()),
    path("people/<str:handle>/block", views.BlockView.as_view()),
]
