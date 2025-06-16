from rest_framework.permissions import IsAuthenticated
from rest_framework.generics import GenericAPIView
from rest_framework.response import Response

from accounts.models import User
from . import serializers
from backlinks.models import SearchResult, Collaborator, Comment, Attachment, Backlink
from backlinks.serializers import CommentSerializer
from .services import save_attachments

from django.db import transaction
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
        return Response({
            "detail": "comment sent!"
        })


class UpdateComment(GenericAPIView):
    permission_classes = [IsAuthenticated]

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