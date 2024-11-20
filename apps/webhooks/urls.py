from django.urls import path
from . import views


urlpatterns = [
    path("stripe", views.StripeWebhook.as_view())
]