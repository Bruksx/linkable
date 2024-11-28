from rest_framework.views import APIView
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import IsAuthenticated
from accounts.models import CartItem
from rest_framework.response import Response
from . import serializers as cart_serializers
from django.db import transaction
from django.shortcuts import get_object_or_404
from backlinks.models import UserBacklink, Backlink
from django_q.tasks import async_task


class CartStats(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, **args):
        count = CartItem.objects.filter(user=request.user).count()
        return Response({
            "count": count
        })


class CartItems(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, **args):
        cart_items = CartItem.objects.filter(user=request.user)
        return Response({
            "cart_items": cart_serializers.CartItemSerializer(cart_items, many=True).data
        })
    

class CartItemDetails(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, cart_item_uid, **args):
        cart_item = get_object_or_404(CartItem, user=request.user, uid=cart_item_uid)
        cart_item.delete()
        return Response({})


class OrderCart(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, **args):
        cart_items = CartItem.objects.filter(user=request.user, search_result__isnull=False)
        available_backlinks = UserBacklink.objects.filter(user=request.user)
        if available_backlinks.count() < cart_items.count():
            return Response({
                "details": "Order unsuccessful: insufficient backlinks available to complete this request."
            }, 403)
        for item in cart_items:
            item.search_result.is_ordered = True
            item.save()
            backlink = Backlink(
                user=request.user,
                search_result=item.search_result,
                order_id=Backlink.get_new_order_id()
            )
            backlink.save()
            #async_task(backlink.create_stripe_price)
            available_backlink = UserBacklink.objects.filter(user=request.user, is_used=False).first()
            available_backlink.is_used = True
            available_backlink.backlink = backlink
            available_backlink.save()
        cart_items.delete()
        return Response({
            "details": "Order successful"
        })