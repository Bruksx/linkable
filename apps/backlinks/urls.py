from django.urls import path
from . import views


urlpatterns = [
    path("industries", views.IndustryList.as_view()),
    path("website", views.CreateWebsite.as_view()),
    path("website/stats", views.WebsiteStats.as_view()),
    path("website/<website_uid>", views.WebsiteDetails.as_view()),
    path("linked-list", views.MyLinkedList.as_view()),
    path("linked-list/<linked_list_uid>", views.MyLinkedListActions.as_view()),
    path("ai-search", views.AISearchViews.as_view())
]