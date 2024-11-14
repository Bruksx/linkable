from django.urls import path
from . import views

urlpatterns = [
    path("stats", views.CartStats.as_view()),
    path("", views.CartItems.as_view()),
    path("order", views.OrderCart.as_view()),
    path("details/<cart_item_uid>", views.CartItemDetails.as_view())
]