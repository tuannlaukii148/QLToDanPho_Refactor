#!/usr/bin/env bash
# Exit on error
set -o errexit

# Cài đặt thư viện
pip install -r requirements.txt

# Gom file tĩnh (CSS/JS)
python manage.py collectstatic --no-input

# Chạy migrate để tạo bảng database
python manage.py migrate