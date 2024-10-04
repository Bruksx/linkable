from django.urls import path
from . import views


urlpatterns = [
    path("send-otp", views.SendOTP.as_view()),
    path("create", views.CreateAccountView.as_view()),
    path("send-password-reset-link", views.SendPasswordResetLink.as_view()),
    path("reset-password", views.ResetPassword.as_view()),
]