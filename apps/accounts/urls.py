from django.urls import path
from . import views
from django.contrib.auth.views import LoginView


urlpatterns = [
    path("login/", LoginView.as_view()),
    path("send-otp", views.SendOTP.as_view()),
    path("", views.AccountViews.as_view()),
    path("send-password-reset-link", views.SendPasswordResetLink.as_view()),
    path("reset-password", views.ResetPassword.as_view()),
    path("login", views.Login.as_view()),
    path("subscription", views.SubscriptionViews.as_view()),
    path("set-plan", views.SetPlan.as_view()),
    path("create-payment-method", views.CreatePaymentMethod.as_view()),
    path("attach-payment-method", views.AttachPaymentMethod.as_view()),
    path("dashboard", views.Dashboard.as_view()),
    path("roles", views.RoleList.as_view()),
    path("interests", views.InterestList.as_view()),
    path("discoveries", views.DiscoveryList.as_view()),
    path("onboard", views.Onboard.as_view()),
    path("contact-sales", views.ContactSales.as_view()),
    path("support", views.CreateSupport.as_view()),
    path("resource", views.ResourceList.as_view()),
    path("update-password", views.UpdatePasswordView.as_view()),
    path("transactions", views.TransactionList.as_view())
]