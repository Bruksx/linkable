from django.urls import path
from . import views


urlpatterns = [
   path("links-i-can-build", views.LinksICanBuildView.as_view()),
   path("links-i-can-build/update", views.UpdateLinksIcanBuild.as_view()),
   path("links-i-can-build/delete", views.DeleteLinkICanBuild.as_view()),
   path("links-i-can-build/<link_uid>", views.LinksICanBuildDetailView.as_view()),
   path("link-requests", views.LinkRequests.as_view()),
   path("link-requests/new", views.NewLinkRequestCount.as_view()),
   path("setup-payout", views.SetupPayout.as_view()),
   path("stripe-login", views.StripeLogin.as_view()),
   path("link-requests/<link_uid>/accept", views.AcceptLinkRequest.as_view()),
   path("link-requests/<link_uid>/reject", views.RejectLinkRequest.as_view()),
   path("link-requests/<link_uid>/built", views.MarkLinkRequestAsBuilt.as_view()),
]