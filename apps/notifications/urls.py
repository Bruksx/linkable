from django.urls import path
from . import views


urlpatterns = [
    path("", views.NotificationList.as_view()),
    path("counts", views.NotificationCounts.as_view()),
    path("read", views.MarkAsRead.as_view()),
    path("archive", views.ArchiveNotifications.as_view()),
]