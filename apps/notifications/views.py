from rest_framework.views import APIView
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from .models import Notification
from accounts.models import User
from . import serializers


class NotificationList(GenericAPIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        user:User = request.user
        _type = request.GET.get("type")
        notifications = Notification.objects.filter(user=user).order_by("-created_at")
        if _type=="archived":
            notifications = notifications.filter(is_archived=True)
        if _type=="all":
            notifications = notifications.filter(is_archived=False)
        page = self.paginate_queryset(notifications)
        data = serializers.NotificationSerializer(page, many=True).data
        return self.get_paginated_response(data)


class NotificationCounts(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        user:User = request.user
        notifications = Notification.objects.filter(user=user)
        archived = notifications.filter(is_archived=True).count()
        activity = notifications.filter(is_archived=False).count()
        return Response({
            "archived": archived,
            "activity": activity,
        })


class MarkAsRead(GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.UpdateNotificationsSerializer

    def post(self, request, *args, **kwargs):
        user:User = request.user
        serializer = serializers.UpdateNotificationsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        notifications = Notification.objects.filter(uid__in=data["notification_uids"], user=user)
        notifications.update(is_read=True)
        return Response({
            "details": "success"
        })


class ArchiveNotifications(GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.UpdateNotificationsSerializer

    def post(self, request, *args, **kwargs):
        user:User = request.user
        serializer = serializers.UpdateNotificationsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        notifications = Notification.objects.filter(uid__in=data["notification_uids"], user=user)
        notifications.update(is_archived=True)
        return Response({
            "details": "success"
        })