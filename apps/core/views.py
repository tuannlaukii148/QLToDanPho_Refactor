from django.shortcuts import render
from django.contrib.auth.decorators import login_required

# 1. Trang Quản lý Hộ gia đình
@login_required
def ho_gia_dinh_list(request):
    return render(request, 'core/ho_gia_dinh_list.html')

# 2. Trang Quản lý Nhân khẩu
@login_required
def thanh_vien_list(request):
    return render(request, 'core/thanh_vien_list.html')

# 3. Trang Khen thưởng
@login_required
def khen_thuong_list(request):
    return render(request, 'core/khen_thuong_list.html')