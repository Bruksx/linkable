"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView

"""schema_view = get_schema_view(
   openapi.Info(
      title="Linkables API",
      default_version='v1',
      description="",
      terms_of_service="",
      contact=openapi.Contact(email="info@link-able.com"),
      license=openapi.License(name="BSD License"),
   ),
   public=True,
)"""
urlpatterns = [
    
]

urlpatterns = [
    path('schema/', SpectacularAPIView.as_view(), name='schema'),
    path('schema/swagger-ui/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('schema/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
    path('admin_linkables_74jcnvmwlpUhs8OOy2nxmls/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('backlinks/', include('backlinks.urls')),
    path('cart/', include('cart.urls')),
    path('authors/',include('authors.urls')),
    path('chats/', include('chats.urls')),
    path('admin/', include('admin_users.urls')),
    path('webhooks/', include('webhooks.urls')),
    path('webhook/', include('webhooks.urls')),
]
