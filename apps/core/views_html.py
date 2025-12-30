# File: apps/core/views_html.py
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
import openpyxl  # Thư viện xử lý Excel
from .models import LichSuPhatThuong

# --- CÁC TRANG HTML CƠ BẢN ---

@login_required
def page_ho_khau(request):
    return render(request, 'core/ho_gia_dinh_list.html')

@login_required
def page_nhan_khau(request):
    return render(request, 'core/thanh_vien_list.html')

@login_required
def page_khen_thuong(request):
    return render(request, 'core/khen_thuong_list.html')


# --- CHỨC NĂNG MỚI: XUẤT EXCEL (HƯỚNG 2) ---

@login_required
def export_khen_thuong(request):
    """Xuất danh sách khen thưởng ra file Excel"""
    
    # 1. Tạo file Excel ảo
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Danh Sach Khen Thuong"

    # 2. Tạo tiêu đề cột (Header)
    headers = ["STT", "Họ Tên", "Mã Hộ", "Phần Thưởng", "Giá Trị", "Đợt Phát", "Ngày Tạo"]
    ws.append(headers)

    # 3. Lấy dữ liệu từ Database (Chỉ lấy đơn ĐÃ DUYỆT)
    queryset = LichSuPhatThuong.objects.filter(trang_thai='DaNhan').select_related('thanh_vien', 'phan_thuong', 'thanh_vien__ho_gia_dinh')

    # 4. Ghi dữ liệu từng dòng
    tong_tien = 0
    for idx, item in enumerate(queryset, 1):
        # Lấy tên chủ hộ hoặc mã hộ (xử lý trường hợp chưa có hộ)
        ma_ho = item.thanh_vien.ho_gia_dinh.ma_ho if item.thanh_vien.ho_gia_dinh else "N/A"
        
        # 🔥 ĐÃ SỬA LỖI TẠI ĐÂY: item.ngay_nhan -> item.ngay_cap_phat
        ngay_tao = item.ngay_cap_phat.strftime("%d/%m/%Y") if item.ngay_cap_phat else ""
        
        row = [
            idx,                                    # STT
            item.thanh_vien.ho_ten,                 # Họ tên
            ma_ho,                                  # Mã hộ
            item.phan_thuong.ten_phan_thuong,       # Tên quà
            item.phan_thuong.gia_tri,               # Giá trị
            item.dot_phat,                          # Đợt phát
            ngay_tao                                # Ngày tạo đơn
        ]
        ws.append(row)
        tong_tien += item.phan_thuong.gia_tri

    # 5. Ghi dòng tổng cộng cuối cùng
    ws.append(["", "", "", "TỔNG CỘNG:", tong_tien, "", ""])

    # 6. Trả về file cho trình duyệt download
    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename="Danh_Sach_Nhan_Qua.xlsx"'
    wb.save(response)
    return response
# --- Thêm vào cuối file apps/core/views_html.py ---

@login_required
def page_tam_tru(request):
    """Trang quản lý Tạm Trú"""
    # Nếu là dân -> đá về dashboard (hoặc bạn có thể cho dân xem lịch sử)
    if not request.user.is_staff and not request.user.is_superuser:
         return redirect('users:dashboard')
    return render(request, 'core/tam_tru_list.html')

@login_required
def page_tam_vang(request):
    """Trang quản lý Tạm Vắng"""
    if not request.user.is_staff and not request.user.is_superuser:
         return redirect('users:dashboard')
    return render(request, 'core/tam_vang_list.html')
# File: apps/core/views_html.py

@login_required
def citizen_history(request):
    """Trang xem lịch sử cư trú dành cho người dân"""
    return render(request, 'core/citizen_history.html')

@login_required
def citizen_declare(request):
    """Trang công dân khai báo tạm trú/tạm vắng"""
    return render(request, 'core/citizen_declare.html')