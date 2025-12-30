# File: apps/core/views_auth.py

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User, update_last_login
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated

# Import Model để thực hiện liên kết
from apps.core.models import ThanhVien

# --- QUAN TRỌNG: THƯ VIỆN ĐỂ HIỆN Ô NHẬP LIỆU TRÊN SWAGGER ---
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi

# ==========================================================
#  MODULE XÁC THỰC (AUTHENTICATION)
# ==========================================================

class RegisterView(APIView):
    """API Đăng ký tài khoản (Có tự động liên kết CCCD)."""
    permission_classes = [AllowAny]

    # --- CẤU HÌNH SWAGGER (Để hiện ô Request Body) ---
    @swagger_auto_schema(
        operation_description="Đăng ký tài khoản mới.",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['username', 'password'],
            properties={
                'username': openapi.Schema(type=openapi.TYPE_STRING, description='Nhập số CCCD'),
                'password': openapi.Schema(type=openapi.TYPE_STRING, description='Mật khẩu'),
                'email': openapi.Schema(type=openapi.TYPE_STRING, description='Email (tùy chọn)'),
            },
        ),
        responses={201: 'Đăng ký thành công', 400: 'Lỗi dữ liệu'}
    )
    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')
        email = request.data.get('email', '')

        # 1. Validate
        if not username or not password:
            return Response({'error': 'Vui lòng điền đầy đủ Tên đăng nhập và Mật khẩu'}, status=status.HTTP_400_BAD_REQUEST)
        
        if len(password) < 6:
            return Response({'error': 'Mật khẩu phải có ít nhất 6 ký tự'}, status=status.HTTP_400_BAD_REQUEST)

        if User.objects.filter(username=username).exists():
            return Response({'error': 'Tên tài khoản này đã được sử dụng'}, status=status.HTTP_400_BAD_REQUEST)

        # 2. Tạo User & Liên kết
        try:
            user = User.objects.create_user(username=username, password=password, email=email)
            
            # --- LOGIC TỰ ĐỘNG LIÊN KẾT ---
            linked_msg = ""
            try:
                nhan_khau = ThanhVien.objects.get(cccd=username)
                nhan_khau.user = user
                nhan_khau.save()
                linked_msg = " và đã liên kết với hồ sơ dân cư"
            except ThanhVien.DoesNotExist:
                linked_msg = " (Chưa tìm thấy hồ sơ dân cư trùng khớp)"
            # -----------------------------

            return Response({
                'message': f'Đăng ký thành công{linked_msg}!',
                'username': user.username
            }, status=status.HTTP_201_CREATED)

        except Exception as e:
            return Response({'error': f'Lỗi hệ thống: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class LoginView(APIView):
    """API Đăng nhập."""
    permission_classes = [AllowAny]

    # --- CẤU HÌNH SWAGGER ---
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['username', 'password'],
            properties={
                'username': openapi.Schema(type=openapi.TYPE_STRING),
                'password': openapi.Schema(type=openapi.TYPE_STRING),
            },
        ),
        responses={200: 'Đăng nhập thành công', 401: 'Sai mật khẩu'}
    )
    def post(self, request):
        username = request.data.get("username")
        password = request.data.get("password")

        user = authenticate(username=username, password=password)

        if not user:
            return Response({"detail": "Sai tài khoản hoặc mật khẩu"}, status=status.HTTP_401_UNAUTHORIZED)
        
        login(request, user)
        update_last_login(None, user)

        role = 'citizen'
        if hasattr(user, 'profile'):
            role = user.profile.role
        elif user.is_staff:
            role = 'admin'

        return Response({
            "message": "Đăng nhập thành công",
            "username": user.username,
            "role": role,
            "is_staff": user.is_staff,
        })


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        logout(request)
        return Response({"message": "Đã đăng xuất thành công"})


class UserProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        role = getattr(user, 'profile', None).role if hasattr(user, 'profile') else 'citizen'
        
        linked_member = getattr(user, 'thanh_vien', None)
        linked_info = None
        if linked_member:
            linked_info = {
                "ho_ten": linked_member.ho_ten,
                "cccd": linked_member.cccd,
                "ho_khau": linked_member.ho_gia_dinh.ma_ho if linked_member.ho_gia_dinh else "Chưa có"
            }

        return Response({
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "role": role,
            "is_staff": user.is_staff,
            "dan_cu_info": linked_info
        })


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['old_password', 'new_password'],
            properties={
                'old_password': openapi.Schema(type=openapi.TYPE_STRING),
                'new_password': openapi.Schema(type=openapi.TYPE_STRING),
            },
        )
    )
    def post(self, request):
        user = request.user
        old_password = request.data.get("old_password")
        new_password = request.data.get("new_password")

        if not user.check_password(old_password):
            return Response({"error": "Mật khẩu cũ không chính xác"}, status=status.HTTP_400_BAD_REQUEST)

        if len(new_password) < 6:
            return Response({'error': 'Mật khẩu mới quá ngắn'}, status=status.HTTP_400_BAD_REQUEST)

        user.set_password(new_password)
        user.save()
        login(request, user)
        return Response({"message": "Đổi mật khẩu thành công"})