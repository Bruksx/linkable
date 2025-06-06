from rest_framework.permissions import IsAuthenticated
from rest_framework.generics import GenericAPIView
from rest_framework.response import Response

from accounts.models import User
from .serializers import CreateCommentSerializer
from backlinks.models import SearchResult, Collaborator, Comment, Attachment, Backlink

from django.db import transaction
from django.shortcuts import get_object_or_404


class CommentViews(GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = CreateCommentSerializer

    @transaction.atomic
    def post(self, request,  format=None):
        user: User = request.user
        serializer = CreateCommentSerializer(data=request.data)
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