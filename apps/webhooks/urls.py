from django.urls import path
from . import views


urlpatterns = [
    path("stripe", views.StripeWebhook.as_view()),
    path("stripe/connect", views.StripeConnectWebhook.as_view())
]