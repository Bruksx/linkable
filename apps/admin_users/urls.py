from django.urls import path
from . import views


urlpatterns = [
    path('user-counts', views.UserCounts.as_view()),
    path('users', views.UserList.as_view()),
    path("users/<user_uid>", views.UserDetails.as_view()),
    path("users/<user_uid>/change-role", views.ChangeRole.as_view()),
    path("users/<user_uid>/toggle-suspend", views.SuspendUserToggle.as_view()),
    path("users/<user_uid>/login", views.LoginAsUser.as_view()),
    path("users/<user_uid>/send-password-reset-email", views.SendPasswordResetEmail.as_view()),
    path("subscription/", views.CreateSubscription.as_view()),
    path("subscription/<subscription_uid>", views.SubscriptionDetails.as_view()),
]