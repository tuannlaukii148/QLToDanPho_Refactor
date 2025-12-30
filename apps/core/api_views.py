# File: apps/core/api_views.py

# ==========================================================
#  IMPORTS (THƯ VIỆN & MODULE)
# ==========================================================
from datetime import date
from django.db import transaction
from django.db.models import Sum, Count
from django.shortcuts import render, get_object_or_404
from django.contrib.auth.models import User

# --- IMPORT ĐỂ TẮT CHECK CSRF ---
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator

# REST Framework Imports
from rest_framework import viewsets, permissions, status, filters
from rest_framework.views import APIView
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.exceptions import ValidationError, PermissionDenied
from rest_framework.parsers import MultiPartParser, FormParser 
from django_filters.rest_framework import DjangoFilterBackend

# Local Imports
from .models import (
    HoGiaDinh, ThanhVien, DanhMucPhanThuong, 
    LichSuPhatThuong, TamTru, TamVang
)
from .serializers import (
    HoGiaDinhSerializer, ThanhVienSerializer, 
    DanhMucPhanThuongSerializer, LichSuPhatThuongSerializer, 
    TamTruSerializer, TamVangSerializer, UserManagementSerializer
)
from .permissions import IsToTruong, IsAdminOrToTruong, IsCanBo

# ==========================================================
#  HELPER CLASSES
# ==========================================================

class IsStaffOrReadOnly(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return request.user and request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser)

# ==========================================================
#  PHẦN 1: QUẢN LÝ DÂN CƯ (CORE)
# ==========================================================

# --- Class 1: Hộ Gia Đình (Logic Tách/Nhập Hộ + BẢO MẬT) ---
@method_decorator(csrf_exempt, name='dispatch')
class HoGiaDinhViewSet(viewsets.ModelViewSet):
    """API Hộ khẩu: Thêm, Sửa, Xóa, Tách hộ, Nhập khẩu"""
    serializer_class = HoGiaDinhSerializer
    
    # Cho phép Dân vào xem (nhưng chỉ xem hộ mình nhờ get_queryset)
    permission_classes = [IsAuthenticated] 
    
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['ma_ho', 'dia_chi', 'chu_ho__ho_ten']
    filterset_fields = ['ma_ho']

    def get_queryset(self):
        user = self.request.user
        # 1. Nếu là Cán bộ (Staff/Manager/Admin) -> Xem hết
        if user.is_staff or (hasattr(user, 'profile') and user.profile.role != 'citizen'):
            return HoGiaDinh.objects.all().order_by('ma_ho')
        
        # 2. Nếu là Dân -> Chỉ xem hộ của mình
        if hasattr(user, 'thanh_vien') and user.thanh_vien.ho_gia_dinh:
            return HoGiaDinh.objects.filter(id=user.thanh_vien.ho_gia_dinh.id)
        
        # 3. Không có quyền -> Không thấy gì
        return HoGiaDinh.objects.none()

    # --- API Tách Hộ (Nghiệp vụ) ---
    @action(detail=True, methods=['post'], url_path='tach-ho')
    @transaction.atomic
    def tach_ho(self, request, pk=None):
        ho_cu = self.get_object()
        data = request.data
        ids_to_move = data.get('thanh_vien_ids', []) 
        dia_chi_moi = data.get('dia_chi_moi')
        chu_ho_moi_id = data.get('chu_ho_moi_id')

        if not ids_to_move or not dia_chi_moi or not chu_ho_moi_id:
            return Response({"error": "Thiếu thông tin (thanh_vien_ids, dia_chi_moi, chu_ho_moi_id)"}, status=400)

        # 1. Tạo hộ mới
        ma_ho_moi = f"HK{date.today().strftime('%y%m%d%H%M')}"
        ho_moi = HoGiaDinh.objects.create(ma_ho=ma_ho_moi, dia_chi=dia_chi_moi)

        # 2. Chuyển thành viên sang hộ mới
        members = ThanhVien.objects.filter(id__in=ids_to_move, ho_gia_dinh=ho_cu)
        members.update(ho_gia_dinh=ho_moi, quan_he_chu_ho='Thành viên', la_chu_ho=False)

        # 3. Set chủ hộ mới
        try:
            new_chu_ho = ThanhVien.objects.get(pk=chu_ho_moi_id)
            if new_chu_ho.ho_gia_dinh != ho_moi:
                new_chu_ho.ho_gia_dinh = ho_moi
            
            new_chu_ho.la_chu_ho = True
            new_chu_ho.quan_he_chu_ho = 'Chủ hộ'
            new_chu_ho.save()

            ho_moi.chu_ho = new_chu_ho
            ho_moi.save()
        except ThanhVien.DoesNotExist:
             return Response({"error": "ID Chủ hộ mới không hợp lệ"}, status=400)

        # 4. Kiểm tra hộ cũ
        if ho_cu.chu_ho_id in ids_to_move:
            ho_cu.chu_ho = None
            ho_cu.save()

        return Response({"message": "Tách hộ thành công", "new_ma_ho": ma_ho_moi})

    # --- API Nhập Khẩu ---
    @action(detail=True, methods=['post'], url_path='nhap-khau')
    def nhap_khau(self, request, pk=None):
        ho_gia_dinh = self.get_object()
        thanh_vien_id = request.data.get('thanh_vien_id')
        quan_he = request.data.get('quan_he', 'Thành viên')

        try:
            tv = ThanhVien.objects.get(pk=thanh_vien_id)
            tv.ho_gia_dinh = ho_gia_dinh
            tv.quan_he_chu_ho = quan_he
            tv.save()
            return Response({"message": "Nhập khẩu thành công"})
        except ThanhVien.DoesNotExist:
            return Response({"error": "Không tìm thấy nhân khẩu"}, status=404)


# --- Class 2: Nhân Khẩu (Logic Duyệt & BẢO MẬT) ---
@method_decorator(csrf_exempt, name='dispatch')
class ThanhVienViewSet(viewsets.ModelViewSet):
    serializer_class = ThanhVienSerializer
    permission_classes = [IsAuthenticated]

    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    search_fields = ['ho_ten', 'cccd', 'ho_gia_dinh__ma_ho']
    filterset_fields = ['gioi_tinh', 'trang_thai', 'la_chu_ho']

    def get_queryset(self):
        user = self.request.user
        # 1. Cán bộ -> Xem hết
        if user.is_staff or (hasattr(user, 'profile') and user.profile.role != 'citizen'):
            return ThanhVien.objects.select_related('ho_gia_dinh').all().order_by('ho_ten')
        
        # 2. Dân -> Chỉ xem thành viên trong hộ mình
        if hasattr(user, 'thanh_vien') and user.thanh_vien.ho_gia_dinh:
            return ThanhVien.objects.filter(ho_gia_dinh=user.thanh_vien.ho_gia_dinh).order_by('ho_ten')
        
        # 3. Hoặc xem chính mình (trường hợp chưa có hộ)
        if hasattr(user, 'thanh_vien'):
             return ThanhVien.objects.filter(id=user.thanh_vien.id)
             
        return ThanhVien.objects.none()

    def perform_create(self, serializer):
        user = self.request.user
        is_manager = False
        
        if user and user.is_authenticated:
            if user.is_staff or user.is_superuser:
                is_manager = True
            elif hasattr(user, 'profile') and user.profile.role in ['admin', 'citizenship_manager', 'manager']:
                is_manager = True

        status = 'ThuongTru' if is_manager else 'ChoDuyet'
        serializer.save(trang_thai=status)

    @action(detail=True, methods=['post'], url_path='duyet')
    def duyet_nhan_khau(self, request, pk=None):
        tv = self.get_object()
        tv.trang_thai = 'ThuongTru'
        tv.save()
        return Response({"message": "Đã duyệt nhân khẩu"})


# ==========================================================
#  PHẦN 6: QUẢN LÝ KHEN THƯỞNG
# ==========================================================

class DanhMucPhanThuongViewSet(viewsets.ModelViewSet):
    queryset = DanhMucPhanThuong.objects.all().order_by('ten_phan_thuong')
    serializer_class = DanhMucPhanThuongSerializer
    permission_classes = [IsStaffOrReadOnly]

@method_decorator(csrf_exempt, name='dispatch')
class LichSuPhatThuongViewSet(viewsets.ModelViewSet):
    """
    API Quản lý phát quà.
    """
    serializer_class = LichSuPhatThuongSerializer
    parser_classes = (MultiPartParser, FormParser) 
    permission_classes = [IsAuthenticated]

    # Phân quyền dữ liệu (Ai xem người nấy)
    def get_queryset(self):
        user = self.request.user
        
        # Nếu là Admin/Cán bộ: Xem hết
        if user.is_staff or (hasattr(user, 'profile') and user.profile.role != 'citizen'):
            return LichSuPhatThuong.objects.select_related('thanh_vien', 'phan_thuong').all().order_by('-ngay_cap_phat')
        
        # Nếu là Dân: Chỉ xem đơn của chính mình
        if hasattr(user, 'thanh_vien'):
            return LichSuPhatThuong.objects.select_related('thanh_vien', 'phan_thuong').filter(thanh_vien__user=user).order_by('-ngay_cap_phat')
            
        return LichSuPhatThuong.objects.none()

    def perform_create(self, serializer):
        serializer.save(trang_thai='ChuaNhan', nguoi_cap=self.request.user)

    @action(detail=True, methods=['post'], url_path='duyet')
    def duyet_qua(self, request, pk=None):
        """Chỉ Cán bộ mới được duyệt"""
        if not (request.user.is_staff or (hasattr(request.user, 'profile') and request.user.profile.role != 'citizen')):
             return Response({'detail': 'Bạn không có quyền duyệt đơn!'}, status=status.HTTP_403_FORBIDDEN)

        record = self.get_object()
        record.trang_thai = 'DaNhan'
        record.nguoi_cap = request.user 
        record.save()
        return Response({"message": "Đã duyệt phát quà"})

    @action(detail=False, methods=['get'], url_path='goi-y-danh-sach')
    def goi_y_danh_sach(self, request):
        loai = request.query_params.get('loai', 'TrungThu')
        today = date.today()
        danh_sach = []
        all_members = ThanhVien.objects.filter(trang_thai='ThuongTru')

        for tv in all_members:
            tuoi = today.year - tv.ngay_sinh.year - ((today.month, today.day) < (tv.ngay_sinh.month, tv.ngay_sinh.day))
            is_eligible = False
            ly_do = ""

            if loai == 'TrungThu' and 0 <= tuoi <= 15:
                is_eligible = True
                ly_do = f"Trẻ em {tuoi} tuổi"
            elif loai == 'HocSinh' and 6 <= tuoi <= 18:
                is_eligible = True
                ly_do = f"Học sinh {tuoi} tuổi"

            if is_eligible:
                danh_sach.append({
                    "id": tv.id,
                    "ho_ten": tv.ho_ten,
                    "ngay_sinh": tv.ngay_sinh,
                    "tuoi": tuoi,
                    "ho_gia_dinh": tv.ho_gia_dinh.ma_ho if tv.ho_gia_dinh else "",
                    "ly_do_de_xuat": ly_do
                })

        return Response({
            "tieu_chi": loai,
            "so_luong_de_xuat": len(danh_sach),
            "danh_sach": danh_sach
        })

# ==========================================================
#  PHẦN 5: QUẢN LÝ CƯ TRÚ (ĐÃ NÂNG CẤP)
# ==========================================================

class TamTruViewSet(viewsets.ModelViewSet):
    queryset = TamTru.objects.all().order_by('-id') # Sắp xếp mới nhất lên đầu
    serializer_class = TamTruSerializer
    permission_classes = [IsAuthenticated]

    # 1. BẢO MẬT: Phân quyền xem dữ liệu
    def get_queryset(self):
        user = self.request.user
        # Cán bộ xem hết
        if user.is_staff or (hasattr(user, 'profile') and user.profile.role != 'citizen'):
            return TamTru.objects.all().order_by('-id')
        
        # Dân chỉ xem của mình
        try:
            # Lấy profile thành viên gắn với user này
            profile = getattr(user, 'thanh_vien', None)
            if profile:
                return TamTru.objects.filter(thanh_vien=profile).order_by('-id')
        except Exception:
            pass
        
        return TamTru.objects.none()

    # 2. TỰ ĐỘNG HÓA & CHẶN SPAM
    def perform_create(self, serializer):
        # Lấy profile thành viên của user đang login
        user_profile = getattr(self.request.user, 'thanh_vien', None)
        
        if not user_profile:
            raise ValidationError({"detail": "Tài khoản của bạn chưa liên kết với dữ liệu dân cư!"})

        # LOGIC CHẶN SPAM: Nếu có đơn 'ChoDuyet' thì chặn
        if TamTru.objects.filter(thanh_vien=user_profile, trang_thai='ChoDuyet').exists():
            raise ValidationError({"detail": "Bạn đang có một hồ sơ Tạm trú đang chờ duyệt. Vui lòng chờ kết quả."})

        # Tự động gán người đăng ký là user này
        serializer.save(thanh_vien=user_profile)

    # 3. DUYỆT ĐƠN
    @action(detail=True, methods=['post'], url_path='duyet')
    def duyet_don(self, request, pk=None):
        if not (request.user.is_staff or request.user.is_superuser):
             return Response({"detail": "Bạn không có quyền duyệt đơn."}, status=403)
        
        don = self.get_object()
        trang_thai_moi = request.data.get('trang_thai')
        ghi_chu = request.data.get('ghi_chu', '')

        if trang_thai_moi in ['DaDuyet', 'TuChoi']:
            don.trang_thai = trang_thai_moi
            don.ghi_chu_can_bo = ghi_chu
            don.save()
            return Response({"message": f"Đã cập nhật trạng thái thành {trang_thai_moi}"})
        return Response({"error": "Trạng thái không hợp lệ"}, status=400)


class TamVangViewSet(viewsets.ModelViewSet):
    queryset = TamVang.objects.all().order_by('-id')
    serializer_class = TamVangSerializer
    permission_classes = [IsAuthenticated]

    # 1. BẢO MẬT
    def get_queryset(self):
        user = self.request.user
        if user.is_staff or (hasattr(user, 'profile') and user.profile.role != 'citizen'):
            return TamVang.objects.all().order_by('-id')
        try:
            profile = getattr(user, 'thanh_vien', None)
            if profile:
                return TamVang.objects.filter(thanh_vien=profile).order_by('-id')
        except Exception:
            pass
        return TamVang.objects.none()

    # 2. TỰ ĐỘNG HÓA & CHẶN SPAM
    def perform_create(self, serializer):
        user_profile = getattr(self.request.user, 'thanh_vien', None)
        
        if not user_profile:
            raise ValidationError({"detail": "Tài khoản chưa liên kết dữ liệu dân cư!"})

        if TamVang.objects.filter(thanh_vien=user_profile, trang_thai='ChoDuyet').exists():
            raise ValidationError({"detail": "Bạn đang có đơn Tạm vắng chờ duyệt. Không thể gửi thêm."})

        serializer.save(thanh_vien=user_profile)

    # 3. DUYỆT ĐƠN
    @action(detail=True, methods=['post'], url_path='duyet')
    def duyet_don(self, request, pk=None):
        if not (request.user.is_staff or request.user.is_superuser):
             return Response({"detail": "Bạn không có quyền duyệt đơn."}, status=403)
        
        don = self.get_object()
        trang_thai_moi = request.data.get('trang_thai')
        ghi_chu = request.data.get('ghi_chu', '')

        if trang_thai_moi in ['DaDuyet', 'TuChoi']:
            don.trang_thai = trang_thai_moi
            don.ghi_chu_can_bo = ghi_chu
            don.save()
            return Response({"message": f"Đã cập nhật trạng thái thành {trang_thai_moi}"})
        return Response({"error": "Trạng thái không hợp lệ"}, status=400)


# ==========================================================
#  PHẦN 7: QUẢN TRỊ NGƯỜI DÙNG
# ==========================================================

class UserManagementViewSet(viewsets.ModelViewSet):
    queryset = UserManagementSerializer.Meta.model.objects.all()
    serializer_class = UserManagementSerializer
    permission_classes = [IsAdminOrToTruong]


# ==========================================================
#  DASHBOARD (BÁO CÁO)
# ==========================================================

class DashboardView(APIView):
    """API Dashboard: Trả về số liệu phù hợp với vai trò người dùng."""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        user = request.user
        role = getattr(user, 'profile', None).role if hasattr(user, 'profile') else 'citizen'
        
        data = {
            "role": role,
            "thong_bao": [] 
        }

        # --- LOGIC CHO CÁN BỘ / TỔ TRƯỞNG (Có thêm biểu đồ) ---
        if user.is_staff or role in ['admin', 'citizenship_manager', 'commendation_manager', 'manager']:
            
            # 1. Số liệu thống kê cơ bản
            so_ho = HoGiaDinh.objects.count()
            so_nhan_khau = ThanhVien.objects.count()
            cho_duyet = ThanhVien.objects.filter(trang_thai='ChoDuyet').count()
            phan_thuong_da_phat = LichSuPhatThuong.objects.filter(trang_thai='DaNhan').count()
            
            total_tamtru = ThanhVien.objects.filter(trang_thai='TamTru').count()
            total_tamvang = ThanhVien.objects.filter(trang_thai='TamVang').count()

            # 2. SỐ LIỆU BIỂU ĐỒ
            nam_count = ThanhVien.objects.filter(gioi_tinh='Nam').count()
            nu_count = ThanhVien.objects.filter(gioi_tinh='Nu').count()

            # Thống kê loại quà
            qua_stats = LichSuPhatThuong.objects.values('phan_thuong__ten_phan_thuong').annotate(so_luong=Count('id'))
            labels_qua = [item['phan_thuong__ten_phan_thuong'] for item in qua_stats]
            data_qua = [item['so_luong'] for item in qua_stats]

            data.update({
                "so_ho": so_ho,
                "total_hogiadinh": so_ho,
                "so_nhan_khau": so_nhan_khau,
                "total_thanhvien": so_nhan_khau,
                "cho_duyet": cho_duyet,
                "phan_thuong_da_phat": phan_thuong_da_phat,
                "total_tamtru": total_tamtru,
                "total_tamvang": total_tamvang,

                "gender_data": [nam_count, nu_count],
                "reward_labels": labels_qua,
                "reward_data": data_qua
            })

        # --- LOGIC CHO NGƯỜI DÂN ---
        else:
            me = getattr(user, 'thanh_vien', None)
            if me:
                my_household = me.ho_gia_dinh
                data.update({
                    "ho_ten": me.ho_ten,
                    "ma_ho": my_household.ma_ho if my_household else "Chưa có",
                    
                    # 🔥 CẬP NHẬT MỚI: Trả về địa chỉ để Frontend tự điền
                    "dia_chi_thuong_tru": my_household.dia_chi if my_household else "Chưa cập nhật",
                    
                    "thanh_vien_trong_ho": my_household.thanh_vien_trong_ho.count() if my_household else 1,
                    "qua_da_nhan": LichSuPhatThuong.objects.filter(thanh_vien__ho_gia_dinh=my_household, trang_thai='DaNhan').count() if my_household else 0,
                    "trang_thai_cu_tru": me.get_trang_thai_display()
                })
            else:
                data["message"] = "Tài khoản chưa liên kết với dữ liệu dân cư"

        return Response(data)