from django.urls import path
from . import views


urlpatterns = [
    path('user-counts', views.UserCounts.as_view()),
    path('users', views.UserList.as_view()),
    path("users/delete/", views.BulkDeleteUsers.as_view()),
    path("users/change-role/", views.BulkChangeRole.as_view()),
    path("users/suspend/", views.BulkSuspendUser.as_view()),
    path("users/send-password-reset-email/", views.BulkSendPasswordResetEmail.as_view()),
    path("users/<user_uid>", views.UserDetails.as_view()),
    path("users/<user_uid>/change-role", views.ChangeRole.as_view()),
    path("users/<user_uid>/toggle-suspend", views.SuspendUserToggle.as_view()),
    path("users/<user_uid>/login", views.LoginAsUser.as_view()),
    path("users/<user_uid>/send-password-reset-email", views.SendPasswordResetEmail.as_view()),
    path("subscription/", views.CreateSubscription.as_view()),
    path("subscription/<subscription_uid>", views.SubscriptionDetails.as_view()),
    path("authors", views.AuthorList.as_view()),
    path("author-sites", views.AuthorSiteList.as_view()),
    path("author-sites/count", views.AuthorSiteCounts.as_view()),
    path("author-sites/accept", views.AcceptAuthorLink.as_view()),
    path("author-sites/reject", views.RejectAuthorLink.as_view()),
    path("author-sites/block", views.BlockAuthorLink.as_view()),
    path("blocked-sites/", views.BlockedLinks.as_view()),
    path("blocked-sites/unblock", views.UnBlockAuthorLink.as_view()),
    path("resources", views.ResourceViews.as_view()),
    path("resources/<resource_uid>", views.ResourceDetailViews.as_view()),
    path("author-plus/", views.AuthorPlusViews.as_view()),
    path("author-plus/<website_uid>/enable", views.EnableAuthorPlus.as_view()),
    path("author-plus/<website_uid>/ineligible", views.MakeIneligibleAuthorPlus.as_view()),
]