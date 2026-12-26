# Khởi tạo Django và kết nối MySQL cho Handicraft

Hướng dẫn chạy trên Windows PowerShell từ `D:\Python\Handicraft`. Lần kiểm thử thành công sử dụng Python **3.12.9**, Django **5.2.20**, Django REST Framework **3.18.3**, `mysqlclient` **2.3.2** và MySQL Server **8.0.44**. Django đã đọc được **4 danh mục** từ database trước khi chuẩn hóa tên. Database dùng từ nay là `handicraft`.

## 1. Chuẩn bị môi trường Python

Nếu thư mục dự án chưa có `.venv`, tạo môi trường ảo một lần.

```powershell
Set-Location 'D:\Python\Handicraft'
python -m venv .venv
```

Trong mỗi terminal PowerShell mới, đứng ở thư mục dự án rồi kích hoạt `.venv`.

```powershell
.\.venv\Scripts\Activate.ps1
```

Cài và kiểm tra thư viện trong `.venv`. Ràng buộc `Django~=5.2.0` cho phép cài các bản vá trong dòng 5.2 LTS.

```powershell
python -m pip install "Django~=5.2.0" "djangorestframework==3.18.3" "mysqlclient==2.3.2"
python --version
django-admin --version
python -m pip check
```

Django 5.2 hỗ trợ MySQL từ 8.0.11. Django 6.1 yêu cầu MySQL từ 8.4 nên phiên bản 6.1.4 cài ban đầu gặp lỗi trên máy chủ MySQL 8.0.44. [Hỗ trợ MySQL trong Django 5.2](https://docs.djangoproject.com/en/5.2/ref/databases/#version-support) · [Hỗ trợ MySQL trong Django 6.1](https://docs.djangoproject.com/en/6.1/ref/databases/#version-support)

## 2. Khởi tạo dự án Django

Nếu thư mục đã có `manage.py` và `config/settings.py`, chuyển sang bước 3. Khi khởi tạo lần đầu, dùng `django-admin` như trong mẫu giảng viên.

```powershell
django-admin startproject config .
```

Dấu `.` đặt `manage.py` trong thư mục `Handicraft`. Package `config` chứa cấu hình và URL gốc. Trong [config/settings.py](../config/settings.py), thêm `"rest_framework",` vào danh sách `INSTALLED_APPS` nếu chưa có. [Cài đặt Django REST Framework](https://www.django-rest-framework.org/#installation)

## 3. Chuẩn bị MySQL và cấu hình Django

Kiểm tra dịch vụ MySQL cục bộ và cổng kết nối.

```powershell
Get-Service -Name MySQL80
Test-NetConnection 127.0.0.1 -Port 3306
```

Trên máy đã kiểm thử, kết quả là `Running` và `TcpTestSucceeded : True`. Nếu dịch vụ đang `Stopped`, mở PowerShell với quyền quản trị, chạy `Start-Service -Name MySQL80`, rồi kiểm tra lại cổng.

Trong HeidiSQL, mở phiên MySQL dùng cho đồ án. Nếu chưa có database và bảng, chạy [handicraft.sql](../database/handicraft.sql). Nếu cần tái lập bộ dữ liệu kiểm thử trên schema mới, chạy [AddData.sql](../database/AddData.sql) một lần. Script dữ liệu mẫu dùng ID cố định, nên kiểm tra dữ liệu hiện có trước khi nạp. [Cấu trúc và kịch bản kiểm thử](handmade-shop-database.md)

Trong `config/settings.py`, khối `DATABASES` hiện đọc các biến môi trường từ `.env` thông qua `load_dotenv(BASE_DIR / ".env")`. Không ghi trực tiếp tài khoản hay mật khẩu MySQL vào code Python. Điền thông tin kết nối trong `.env` (đã được Git bỏ qua), trong đó tên database là `DB_NAME=handicraft`.

```python
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": os.environ["DB_NAME"],
        "USER": os.environ["DB_USER"],
        "PASSWORD": os.environ["DB_PASSWORD"],
        "HOST": os.environ["DB_HOST"],
        "PORT": os.environ["DB_PORT"],
    }
}
```

`ENGINE` chọn backend MySQL của Django, backend dùng `mysqlclient` để gửi truy vấn. `NAME` là tên database lấy từ cấu hình môi trường; `DB_USER`, `DB_PASSWORD`, `DB_HOST` và `DB_PORT` cần khớp với phiên kết nối MySQL trong HeidiSQL.

## 4. Kiểm thử từ PowerShell

Lưu `config/settings.py`. Nếu đang ở dấu nhắc Python `>>>`, gõ `exit()` để quay lại PowerShell. Tham số `--settings=config.settings` chỉ định cấu hình Django và `--pythonpath=.` thêm thư mục hiện tại vào đường dẫn import.

```powershell
django-admin check --settings=config.settings --pythonpath=.
```

Kết quả mong đợi là `System check identified no issues`. Để xác nhận Django thực sự truy vấn đúng database, dán nguyên dòng sau vào PowerShell.

```powershell
django-admin shell --settings=config.settings --pythonpath=. -c "from django.db import connection; cursor = connection.cursor(); cursor.execute('SELECT DATABASE(), VERSION()'); print('Database and MySQL version:', cursor.fetchone()); cursor.execute('SELECT COUNT(*) FROM categories'); print('Categories:', cursor.fetchone()[0]); cursor.close()"
```

Database cấu hình hiện tại là `handicraft`. Sau khi chuyển dữ liệu từ database cũ, cần kiểm tra lại kết nối. Trong lần kiểm thử trước khi đổi tên, MySQL là `8.0.44` và bộ dữ liệu mẫu cho kết quả `Categories: 4`. Nếu nhận `Categories: 0`, truy vấn đã đọc được bảng và bảng hiện trống. Phép thử dùng hai câu `SELECT` và có thể chạy trước `migrate`.

Để kiểm tra server phát triển, chạy lệnh sau rồi mở [trang gốc](http://127.0.0.1:8000/). Với bộ khung mới, Django sẽ hiện trang chào mặc định. Dùng `Ctrl+C` để dừng server.

```powershell
django-admin runserver --settings=config.settings --pythonpath=.
```

## 5. Lỗi và cảnh báo đã gặp

| Dấu hiệu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `SyntaxError: invalid syntax` tại `connectionwith` | Đoạn Python nhiều dòng bị dán dính vào một dòng trong `>>>`. | Thoát bằng `exit()` và dùng lệnh `django-admin shell ... -c` ở bước 4 ngay trong PowerShell. |
| Traceback đi qua `django/db/backends/sqlite3/base.py` khi gọi `SELECT DATABASE()` | `config/settings.py` vẫn đang dùng backend SQLite mặc định. | Sửa khối `DATABASES` hiện có thành cấu hình MySQL, lưu file và mở phiên Django shell mới. |
| `OperationalError (2002)` kèm mã Windows `10060` | Kết nối TCP tới MySQL bị hết thời gian chờ ở lần kiểm tra đó. Kết quả về sau từ PowerShell của người dùng xác nhận dịch vụ chạy và cổng thông. | Dùng `Get-Service` và `Test-NetConnection` để kiểm tra. Nếu cổng chưa thông, đối chiếu máy chủ và cổng với phiên HeidiSQL kết nối được. |
| `NotSupportedError: MySQL 8.4 or later is required (found 8.0.44)` | Django 6.1.4 đã mở được kết nối nhưng từ chối phiên bản MySQL 8.0.44. | Cài `Django~=5.2.0` trong `.venv`, kiểm tra phiên bản rồi chạy lại truy vấn. Sau khi đổi phiên bản, phép thử trả về `Categories: 4`. |
| `You have 18 unapplied migration(s)` ở lần chạy đầu | Các migration mặc định của `admin`, `auth`, `contenttypes` và `sessions` chưa được áp dụng. | Tiếp tục phép thử đọc bảng có sẵn. Trước lần `migrate` đầu tiên trên MySQL, chốt cách tích hợp bảng `users` của đồ án với Django Auth. |

## Chuẩn hóa tên database

Django đọc `DB_NAME=handicraft` từ `.env`; `.env.example` cũng sử dụng cùng tên. Nếu đang có database `handmade_shop`, dừng server Django, sao lưu rồi tạo database `handicraft` với cùng collation `utf8mb4_0900_as_ci`. Trong HeidiSQL, dùng **Export database as SQL**, chọn toàn bộ đối tượng, xuất cả cấu trúc và dữ liệu sang database mới. Không chọn Drop. Kiểm tra số dòng, khóa ngoại, lịch sử `django_migrations` (nếu có) và kết nối Django trước khi cân nhắc xóa database cũ. Không chạy lại script tạo bảng hoặc AddData.sql lên bản sao đã có dữ liệu.
