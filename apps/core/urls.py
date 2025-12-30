# File: apps/core/urls.py
from django.contrib.auth import views as auth_views
from django.urls import path, include
from rest_framework.routers import DefaultRouter

# 1. Import các Module logic
from . import api_views       
from . import views_auth      
from . import views_html      

# 2. Khởi tạo Router cho API
router = DefaultRouter()
router.register(r'ho-gia-dinh', api_views.HoGiaDinhViewSet, basename='hogiadinh')
router.register(r'thanh-vien', api_views.ThanhVienViewSet, basename='thanhvien')
router.register(r'danh-muc-phan-thuong', api_views.DanhMucPhanThuongViewSet, basename='phanthuong')
router.register(r'lich-su-phan-thuong', api_views.LichSuPhatThuongViewSet, basename='lichsu')
router.register(r'tam-tru', api_views.TamTruViewSet, basename='tamtru')
router.register(r'tam-vang', api_views.TamVangViewSet, basename='tamvang')
router.register(r'quan-ly-user', api_views.UserManagementViewSet, basename='quanlyuser')

# 3. Định nghĩa URL
urlpatterns = [
    # --- A. API ENDPOINTS ---
    path('', include(router.urls)), 
    path('dashboard-data/', api_views.DashboardView.as_view(), name='api_dashboard'),

    # --- B. AUTHENTICATION API ---
    path('auth/register/', views_auth.RegisterView.as_view(), name='auth_register'),
    path('auth/login/', views_auth.LoginView.as_view(), name='auth_login'),
    path('auth/logout/', views_auth.LogoutView.as_view(), name='auth_logout'),
    path('auth/change-password/', views_auth.ChangePasswordView.as_view(), name='auth_change_password'),
    path('me/', views_auth.UserProfileView.as_view(), name='my_profile'),

    # --- C. FRONTEND PAGES ---
    path('quan-ly/ho-khau/', views_html.page_ho_khau, name='page_ho_khau'),
    path('quan-ly/nhan-khau/', views_html.page_nhan_khau, name='page_nhan_khau'),
    path('quan-ly/khen-thuong/', views_html.page_khen_thuong, name='page_khen_thuong'),

    # 🔥 ĐƯỜNG DẪN MỚI (HƯỚNG 2): XUẤT EXCEL
    path('export/khen-thuong/', views_html.export_khen_thuong, name='export_khen_thuong'),

    path('quan-ly/tam-tru/', views_html.page_tam_tru, name='page_tam_tru'),
    path('quan-ly/tam-vang/', views_html.page_tam_vang, name='page_tam_vang'),

    path('cong-dan/lich-su-cu-tru/', views_html.citizen_history, name='citizen_history'),
    path('cong-dan/khai-bao/', views_html.citizen_declare, name='citizen_declare'),

    path('doi-mat-khau/', 
         auth_views.PasswordChangeView.as_view(
             template_name='registration/password_change.html',
             success_url='/users/dashboard/?changed=true'
         ), 
         name='password_change'),
]
