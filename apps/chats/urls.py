from django.urls import path
from . import views

urlpatterns = [
    path("comments", views.CreateCommentView.as_view()),
    path("comments/<comment_uid>/", views.CommentDetailViews.as_view())
]