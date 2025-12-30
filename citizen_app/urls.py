# File: citizen_app/urls.py

from django.contrib import admin
from django.urls import path, include
from django.shortcuts import redirect
from django.conf import settings
from django.conf.urls.static import static

# --- 1. IMPORT THƯ VIỆN SWAGGER (MỚI BỔ SUNG LẠI) ---
from rest_framework import permissions
from drf_yasg.views import get_schema_view
from drf_yasg import openapi

# --- 2. CẤU HÌNH TRANG TÀI LIỆU API ---
schema_view = get_schema_view(
   openapi.Info(
      title="Tài Liệu API Quản Lý Tổ Dân Phố",
      default_version='v1',
      description="Tài liệu chi tiết để test API (Đăng ký, Đăng nhập, Tách hộ...)",
      contact=openapi.Contact(email="admin@todanpho.com"),
   ),
   public=True,
   permission_classes=(permissions.AllowAny,),
)

# --- 3. CẤU HÌNH URL CHÍNH ---
urlpatterns = [
    path('admin/', admin.site.urls),

    # App Users (Login/Dashboard cũ)
    path('users/', include('apps.users.urls')),

    # App Core (API Logic mới)
    path('api/', include('apps.core.urls')),

    # --- ĐƯỜNG DẪN SWAGGER (QUAN TRỌNG) ---
    path('swagger/', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),
    path('redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),

    # Chuyển hướng trang chủ về Login
    path('', lambda request: redirect('users:login')), 
]

# --- CẤU HÌNH MEDIA (Ảnh) ---
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)