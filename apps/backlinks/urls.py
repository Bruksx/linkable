from django.urls import path
from . import views


urlpatterns = [
    path("industries", views.IndustryList.as_view()),
    path("website", views.CreateWebsite.as_view()),
    path("website/stats", views.WebsiteStats.as_view()),
    path("website/<website_uid>", views.WebsiteDetails.as_view()),
    path("website/<website_uid>/contact-sales", views.ContactSales.as_view()),
    path("website/<website_uid>/change-remove", views.PauseWebsite.as_view()),
    path("linked-list", views.MyLinkedList.as_view()),
    path("linked-list/<link_list_uid>", views.MyLinkedListActions.as_view()),
    path("ai-search", views.AISearchViews.as_view()),
    path("ai-search/stats", views.AISearchStats.as_view()),
    path("ai-search/<ai_search_uid>/", views.AISearchDetails.as_view()),
    path("ai-search/stats", views.AISearchResultsStats.as_view()),
    path("ai-search/<ai_search_uid>/save", views.SaveSearch.as_view()),
    path("ai-search/<ai_search_uid>/hide", views.HideSearch.as_view()),
    path("ai-search/<ai_search_uid>/undo", views.UndoSearch.as_view()),
    path("ai-search/<ai_search_uid>/rerun", views.RerunSearch.as_view()),
    path("ai-search/save", views.BulkSaveSearch.as_view()),
    path("ai-search/hide", views.BulkHideSearch.as_view()),
    path("ai-search/result/<search_result_uid>/add-to-cart", views.AddSearchResultToCart.as_view()),
    path("ai-search/result/add-to-cart", views.AddSearchResultsToCart.as_view()),
    path("ai-search/result/interested", views.SearchResultInterested.as_view()),
    path("ai-search/result/not-interested", views.SearchResultNotInterested.as_view()),
    path("ai-search/retrieve/<ai_search_uid>/", views.RetrieveAIsearch.as_view()),
    path("site", views.MySites.as_view()),
    path("site/<site_uid>/", views.MySiteDetails.as_view()),
    path("site/delete", views.DeleteSites.as_view()),
    path("", views.BacklinkViews.as_view()),
    path("<backlink_uid>/checkout", views.GenerateCheckOutUrl.as_view()),
]