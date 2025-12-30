from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import User  # <--- Quan trọng: Để lấy danh sách User

# ==========================================================
# 1. XỬ LÝ ĐĂNG NHẬP / ĐĂNG XUẤT
# ==========================================================

def login_view(request):
    """
    Xử lý đăng nhập người dùng
    """
    # Nếu đã đăng nhập -> Chuyển hướng sang Dashboard ngay
    if request.user.is_authenticated:
        return redirect('users:dashboard')
    
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            
            if user is not None:
                login(request, user)
                # Thông báo chào mừng lịch sự
                messages.success(request, f'Xin chào {username}! Chúc bạn một ngày làm việc hiệu quả.')
                return redirect('users:dashboard')
            else:
                messages.error(request, 'Tên đăng nhập hoặc mật khẩu không đúng')
        else:
            messages.error(request, 'Thông tin đăng nhập không hợp lệ')
    else:
        form = AuthenticationForm()
    
    return render(request, 'users/login.html', {'form': form})


@login_required
def logout_view(request):
    """
    Xử lý đăng xuất
    """
    logout(request)
    messages.info(request, 'Bạn đã đăng xuất khỏi hệ thống.')
    return redirect('users:login')


# ==========================================================
# 2. DASHBOARD & QUẢN TRỊ
# ==========================================================

@login_required
def dashboard_view(request):
    """
    Trang Dashboard chính.
    Logic hiển thị dữ liệu đã được chuyển sang JavaScript (API) ở file template dashboard.html
    để đảm bảo hiệu suất và vẽ biểu đồ đẹp hơn.
    """
    return render(request, 'users/dashboard.html')


@login_required
def manage_users(request):
    """
    Trang quản lý danh sách tài khoản (Chỉ dành cho Cán bộ/Admin)
    """
    # 1. Bảo mật: Kiểm tra quyền Admin/Staff
    if not request.user.is_staff:
        messages.warning(request, "Bạn không có quyền truy cập trang quản trị hệ thống!")
        return redirect('users:dashboard')

    # 2. Lấy danh sách user (Tối ưu query với select_related profile)
    # Sắp xếp người mới tạo lên đầu
    try:
        list_users = User.objects.select_related('profile').all().order_by('-date_joined')
    except:
        # Fallback nếu chưa có quan hệ profile
        list_users = User.objects.all().order_by('-date_joined')

    context = {
        'list_users': list_users
    }
    return render(request, 'users/manage_users.html', context)