from django.urls import path
from . import views


urlpatterns = [
    path("stripe", views.StripeWebhook.as_view()),
    path("stripe/connect", views.StripeConnectWebhook.as_view()),
    path("ai/save-scrape-results", views.AIScrapedWebsites.as_view()),
    path("ai/search-result/<search_result_uid>/submit", views.SubmitAISearchResults.as_view())
]