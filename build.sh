#!/usr/bin/env bash
# Thoát ngay nếu có lỗi
set -o errexit

# Cài đặt thư viện
pip install -r requirements.txt

# Gom file tĩnh
python manage.py collectstatic --no-input

# Chạy migrate dữ liệu
python manage.py migrate

# LỆNH TẠO ADMIN TỰ ĐỘNG (Thay đổi username và password theo ý bạn)
python manage.py shell -c "from django.contrib.auth import get_user_model; User = get_user_model(); User.objects.create_superuser('admin_moi', 'admin@example.com', 'matkhau123') if not User.objects.filter(username='admin_moi').exists() else print('Admin da ton tai')"