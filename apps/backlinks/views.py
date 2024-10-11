from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .models import Industry, Website
from core.serializers import NameUIDSerializer
from . import serializers
from rest_framework.generics import GenericAPIView
from core.mixins import ValidateSerializerMixin
from django.shortcuts import get_object_or_404


# Create your views here.
class IndustryList(APIView):
    def get(self, request, format=None):
        industries = Industry.objects.order_by("name")
        industry_jsons = NameUIDSerializer(industries, many=True).data
        return Response({
            "industries": industry_jsons
        })


class CreateWebsite(GenericAPIView, ValidateSerializerMixin):
    serializer_class = serializers.CreateWebsiteSerializer
    permission_classes = [IsAuthenticated]

    def get(self, request, **args):
        websites = Website.objects.filter(user=request.user)
        page = self.paginate_queryset(websites)
        return self.get_paginated_response(serializers.WebsiteSerializer(page, many=True).data)

    def post(self, request, **args):
        valid_data = self.validate_serializer(request)
        industry = get_object_or_404(Industry, uid= valid_data.pop("industry_uid"))
        website = Website(
            user=request.user,
            **valid_data,
            industry=industry,
        )
        website.save()
        return Response({
            "website": serializers.WebsiteSerializer(website).data
        })
    
    
class WebsiteDetails(GenericAPIView, ValidateSerializerMixin):
    serializer_class = serializers.UpdateWebsiteSerializer
    permission_classes = [IsAuthenticated]

    def get(self, request, website_uid, **args):
        website = Website.objects.filter(uid=website_uid).first()
        return Response({
            "website":serializers.WebsiteSerializer(website).data
        })

    def put(self, request, website_uid ,**args):
        valid_data = self.validate_serializer(request)
        industry = get_object_or_404(Industry, uid= valid_data.pop("industry_uid"))
        website = Website.objects.filter(user=request.user, uid=website_uid).first()
        website.industry = industry
        for attr in dict(**valid_data):
            setattr(website, attr, dict(**valid_data).get(attr))
        website.save()
        return Response({
            "website": serializers.WebsiteSerializer(website).data
        })
    
    def get_serializer(self, *args, **kwargs):
        if self.request.method == "get":
            return serializers.WebsiteSerializer
        return super().get_serializer(*args, **kwargs)