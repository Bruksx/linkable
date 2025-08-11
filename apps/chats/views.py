from rest_framework.permissions import IsAuthenticated
from rest_framework.generics import GenericAPIView
from rest_framework.response import Response
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi

from accounts.models import User
from . import serializers
from backlinks.models import SearchResult, Collaborator, Comment, Attachment, Backlink
from backlinks.serializers import CommentSerializer
from .services import save_attachments
from notifications.services import NotificationService

from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404


class CreateCommentView(GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.CreateCommentSerializer

    @transaction.atomic
    def post(self, request,  format=None):
        user: User = request.user
        serializer = serializers.CreateCommentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        valid_data = serializer.validated_data
        search_result_uid = valid_data.get("search_result_uid")
        backlink_uid = valid_data.get("backlink_uid")
        search_result = None
        backlink = None
        if search_result_uid:
            search_result = get_object_or_404(SearchResult, uid=search_result_uid)
            collaborator = Collaborator.objects.filter(ai_search=search_result.ai_search, user=user).first()
            if not collaborator:
                return Response({
                    "detail": "not allowed! You are not a collaborator"
                }, 403)
        if valid_data.get("backlink_uid"):
            backlink = get_object_or_404(Backlink, uid=backlink_uid, user=user)
        comment = Comment(
            user=user,
            text=valid_data["text"],
            type=Comment.CommentTypeEnum.TEXT.value,
            search_result=search_result,
            backlink=backlink
        )
        comment.save()
        for attch in valid_data["attachments"]:
            attachment = Attachment(
                comment=comment,
                image=attch,
            )
            attachment.save()
        if search_result:
            NotificationService.create_comment_notification(comment)
        return Response({
            "detail": "comment sent!"
        })
    
    @swagger_auto_schema(
        operation_description="get comments",
        manual_parameters=[
            openapi.Parameter(
                'backlink_uid',
                openapi.IN_QUERY,
                description="Filter items by backlink",
                type=openapi.FORMAT_UUID
            ),
            openapi.Parameter(
                'search_result_uid',
                openapi.IN_QUERY,
                description="Filter items by search result",
                type=openapi.FORMAT_UUID
            )
        ],
        responses={200: CommentSerializer()},
    )
    def get(self, request):
        user: User = request.user
        serializer = serializers.GetCommentSerialier(data=request.GET)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        comments = Comment.objects.all().order_by("-created_at")
        backlink_uid = data.get("backlink_uid")
        search_result_uid = data.get("search_result_uid")
        if backlink_uid:
            backlink = get_object_or_404(Backlink, uid=backlink_uid)
            ownwer = backlink.user == user
            collaborator = None
            if backlink.search_result:
                collaborator = Collaborator.objects.filter(ai_search=backlink.search_result.ai_search, user=user)
            if not (ownwer or collaborator):
                return Response({
                    "details": "Not allowed!"
                })
            comments = comments.filter(backlink=backlink)
        if search_result_uid:
            search_result = get_object_or_404(SearchResult, uid=search_result_uid)
            ownwer = search_result.ai_search.user == user
            collaborator = Collaborator.objects.filter(ai_search=search_result.ai_search, user=user)
            if not (ownwer or collaborator):
                return Response({
                    "details": "Not allowed!"
                })
            comments = comments.filter(
                Q(search_result=search_result) | Q(backlink__search_result=search_result)
            )
        page = self.paginate_queryset(comments)
        return self.get_paginated_response(CommentSerializer(page, many=True).data)
        


class CommentDetailViews(GenericAPIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        responses={200: CommentSerializer()},
        operation_description="update comment"
    )
    def patch(self, request, comment_uid, *args, **kwargs):
        serializer = serializers.PatchCommentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user: User = request.user
        comment = get_object_or_404(Comment, uid=comment_uid)
        if not comment.user == user:
            return Response({
                "detail": "not allowed!"
            }, 403)
        data = serializer.validated_data
        if data.get("text"):
            comment.text = data.get("text")
        if data.get("attachments"):
            save_attachments(comment, data["attachments"])
        comment.save()
        return Response({
            "comment": CommentSerializer(comment).data
        })
    
    @swagger_auto_schema(
        responses={200: CommentSerializer()},
        operation_description="update comment"
    )
    def put(self, request, comment_uid, *args, **kwargs):
        serializer = serializers.PutCommentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user: User = request.user
        comment = get_object_or_404(Comment, uid=comment_uid)
        if not comment.user == user:
            return Response({
                "detail": "not allowed!"
            }, 403)
        data = serializer.validated_data
        comment.text = data.get("text")
        if data.get("attachments"):
            save_attachments(comment, data["attachments"])
        Attachment.objects.filter(comment=comment).exclude(uid__in=data.get("attachment_uids", [])).delete()
        comment.save()
        return Response({
            "comment": CommentSerializer(comment).data
        })
    
    @swagger_auto_schema(
        responses={200: CommentSerializer()},
        operation_description="delete comment"
    )
    def delete(self, request, comment_uid, *args, **kwargs):
        comment = get_object_or_404(Comment, uid=comment_uid)
        if not comment.user == request.user:
            return Response({
                "detail": "not allowed!"
            }, 403)
        comment.delete()
        return Response({})