# Luồng đăng ký tài khoản — Handicraft

Tài liệu tóm tắt API đăng ký hiện tại, từ HTTP request đến MySQL và HTTP response.
Thiết kế lớp tài khoản và các câu hỏi OOP xem thêm tại [accounts-design-and-qa.md](accounts-design-and-qa.md).

## 1. Đặc tả API

| Thành phần | Giá trị |
| --- | --- |
| Phương thức | POST |
| Endpoint | `/api/auth/register/` |
| URL cục bộ | `http://127.0.0.1:8000/api/auth/register/` |
| Content-Type | `application/json` |
| Quyền truy cập | Công khai (`AllowAny`), không cần đăng nhập |
| Bảng dữ liệu | `handmade_shop.users` |

Ví dụ request body trong Postman (dùng tài khoản thử nghiệm):

```json
{
    "full_name": "Nguyễn Văn An",
    "email": "an.test@example.com",
    "password": "Example123!New"
}
```

API chỉ tiếp nhận họ tên, email và mật khẩu để tạo tài khoản. ID do MySQL cấp; vai trò do backend gán là `CUSTOMER`. Client không thể tự gán vai trò `ADMIN` bằng request đăng ký.

## 2. Sơ đồ tổng thể

```text
Postman: POST /api/auth/register/
    |
    v
config/urls.py: include("apps.accounts.urls")
    |
    v
apps/accounts/urls.py: views.register
    |
    v
apps/accounts/views.py: register(request)
    |
    v
RegisterSerializer(data=request.data)
    |
    +-- is_valid()
    |     +-- Kiểm tra các trường
    |     +-- validate_email(): kiểm tra email trùng
    |     +-- validate(): kiểm tra chính sách mật khẩu
    |     +-- Nếu sai: Response 400
    |
    v
serializer.save()
    |
    v
RegisterSerializer.create(validated_data)
    |
    v
UserManager.create_user()
    |
    +-- Customer(...)             [user.py]
    +-- self.model(...)           [models.py]
    +-- user_record.set_password()
    +-- user_record.save()
    |
    v
MySQL: handmade_shop.users
    |
    v
Đối tượng User Django được trả về
    |
    v
UserSerializer(user_record).data
    |
    v
Response 201 Created -> Postman
```

## 3. Vai trò từng file và phương thức

| Thứ tự | File | Hàm/lớp | Công việc |
| --- | --- | --- | --- |
| 1 | [config/urls.py](../config/urls.py) | `include("apps.accounts.urls")` | Chuyển URL bắt đầu bằng `api/auth/` sang app accounts. |
| 2 | [apps/accounts/urls.py](../apps/accounts/urls.py) | `path("register/", views.register)` | Ánh xạ phần URL còn lại đến hàm đăng ký. |
| 3 | [apps/accounts/views.py](../apps/accounts/views.py) | `register(request)` | Nhận request, gọi Serializer, xử lý kết quả và trả response. |
| 4 | [apps/accounts/serializers.py](../apps/accounts/serializers.py) | `RegisterSerializer` | Kiểm tra input, gọi manager để tạo tài khoản. |
| 5 | [apps/accounts/models.py](../apps/accounts/models.py) | `UserManager.create_user()` | Dùng lớp nghiệp vụ, tạo model, băm mật khẩu và lưu MySQL. |
| 6 | [apps/accounts/user.py](../apps/accounts/user.py) | `Customer` | Biểu diễn khách hàng bằng Python thuần và cung cấp vai trò CUSTOMER. |
| 7 | [apps/accounts/models.py](../apps/accounts/models.py) | `User(AbstractBaseUser)` | Ánh xạ model Django vào bảng users. |
| 8 | [apps/accounts/serializers.py](../apps/accounts/serializers.py) | `UserSerializer` | Chọn các trường an toàn để trả về client. |
| 9 | [apps/accounts/views.py](../apps/accounts/views.py) | `Response(...)` | Trả dữ liệu và mã trạng thái HTTP cho Postman. |

## 4. Luồng xử lý chi tiết

### 4.1. View tiếp nhận request

`@api_view(["POST"])` giới hạn phương thức HTTP, còn `@permission_classes([AllowAny])` cho phép truy cập công khai.

```python
serializer = RegisterSerializer(data=request.data)

if not serializer.is_valid():
    return Response(
        serializer.errors,
        status=status.HTTP_400_BAD_REQUEST,
    )
```

DRF phân tích JSON thành `request.data`. Việc khởi tạo Serializer chưa tạo tài khoản, và `is_valid()` chỉ thực hiện kiểm tra:

- Họ tên bắt buộc, không rỗng, tối đa 255 ký tự; bỏ khoảng trắng đầu/cuối.
- Email bắt buộc, đúng định dạng, tối đa 254 ký tự.
- `validate_email(value)` chuẩn hóa tên miền email bằng `normalize_email()`, rồi dùng `User.objects.filter(email__iexact=...).exists()` để kiểm tra email đã tồn tại (không phân biệt hoa thường).
- Mật khẩu bắt buộc, không rỗng, giữ nguyên khoảng trắng và có `write_only=True`.
- `validate(attrs)` tạo một model User tạm trong bộ nhớ và gọi `validate_password()` theo `AUTH_PASSWORD_VALIDATORS` trong settings.py. Model tạm không được lưu.

Nếu hợp lệ, `serializer.validated_data` chứa dữ liệu đã kiểm tra. Nếu không hợp lệ, `serializer.errors` chứa lỗi tương ứng.

### 4.2. Serializer tạo tài khoản

```python
user_record = serializer.save()
```

Do Serializer được khởi tạo bằng `data=...` và không nhận model có sẵn, DRF gọi `RegisterSerializer.create(validated_data)`. Hàm lấy ba trường đầu vào và gọi:

```python
user_record = User.objects.create_user(
    email=email,
    full_name=full_name,
    password=password,
)
```

Lệnh nằm trong `transaction.atomic()`. Nếu hai yêu cầu đăng ký cùng email vượt qua kiểm tra ban đầu, ràng buộc UNIQUE của MySQL ngăn chèn trùng. Khi gặp IntegrityError, Serializer kiểm tra lại email và chuyển lỗi trùng thành ValidationError (HTTP 400 do DRF xử lý); lỗi toàn vẹn khác được phát sinh lại.

### 4.3. UserManager và hai đối tượng User

`create_user()` thực hiện theo thứ tự:

1. Kiểm tra mật khẩu không rỗng.
2. Tạo `customer = Customer(full_name=full_name, email=email)` từ user.py. Đối tượng nghiệp vụ có họ tên, email và vai trò CUSTOMER; không lưu trực tiếp vào MySQL.
3. Chuẩn hóa email rồi gọi `self.model(...)` để tạo đối tượng User Django. `self.model` là lớp model được liên kết với `objects = UserManager()`.
4. Gọi `user_record.set_password(password)` để băm mật khẩu trong bộ nhớ.
5. Gọi `user_record.save(using=self._db)` để INSERT bản ghi vào bảng users.
6. Trả về model User vừa lưu, có ID do database cấp.

| Thuộc tính / dữ liệu | Cột MySQL | Nguồn |
| --- | --- | --- |
| `id` | `id` | AUTO_INCREMENT của MySQL |
| `full_name` | `full_name` | customer.full_name |
| `email` | `email` | Email đã chuẩn hóa |
| `password` | `password_hash` | Kết quả của set_password() (`db_column="password_hash"`) |
| `role` | `role` | customer.role.value = CUSTOMER |

Trong settings.py, `AUTH_USER_MODEL = "accounts.User"` chọn model Django này. Model có `db_table = "users"` và `managed = False`: cấu trúc bảng vẫn do SQL quản lý, còn ORM có thể đọc và ghi dữ liệu.

### 4.4. Trả thông tin tài khoản

```python
user_serializer = UserSerializer(user_record)
response_data = {
    "message": "Đăng ký tài khoản thành công.",
    "user": user_serializer.data,
}
return Response(
    response_data,
    status=status.HTTP_201_CREATED,
)
```

UserSerializer chỉ khai báo bốn trường đọc: id, full_name, email, role. Mật khẩu thô và password_hash không được trả về.

Ví dụ HTTP 201 Created (ID minh họa):

```json
{
    "message": "Đăng ký tài khoản thành công.",
    "user": {
        "id": 910006,
        "full_name": "Nguyễn Văn An",
        "email": "an.test@example.com",
        "role": "CUSTOMER"
    }
}
```

API đăng ký hiện tại không trả token, không tạo phiên đăng nhập và không xác minh quyền sở hữu email. Việc chuyển model thành domain user bằng `to_domain_user()` cũng không nằm trong luồng đăng ký này.

## 5. Phân biệt các thành phần dễ nhầm

| Thành phần | Ý nghĩa |
| --- | --- |
| `RegisterSerializer(data=request.data)` | Nhận dữ liệu đầu vào để kiểm tra (deserialization). |
| `serializer.is_valid()` | Kiểm tra dữ liệu, chưa INSERT. |
| `serializer.save()` | Phương thức DRF, gọi create() trong trường hợp đăng ký. |
| `user_record.save()` | Phương thức Django ORM, thực hiện lưu bản ghi xuống database. |
| `UserSerializer(user_record)` | Nhận model đã có để biểu diễn dữ liệu đầu ra (serialization). |
| `UserSerializer.data` (trên instance) | Dữ liệu được chọn để renderer của DRF xuất thành JSON. |

## 6. Kịch bản kiểm thử

Mở PowerShell, bảo đảm MySQL đang chạy rồi chạy trong thư mục Handicraft:

```powershell
.\.venv\Scripts\Activate.ps1
python manage.py check
python manage.py runserver
```

Gọi endpoint từ Postman với JSON ở mục 1. Dùng email kiểm thử chưa tồn tại cho ca thành công.

| Ca | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| 1 | Dữ liệu hợp lệ, email chưa tồn tại | 201, tạo một user CUSTOMER, trả id/full_name/email/role. |
| 2 | Gửi lại email của ca 1 hoặc biến thể chữ hoa/thường | 400, báo email đã sử dụng, không tạo thêm bản ghi. |
| 3 | Email sai định dạng | 400, lỗi trường email. |
| 4 | Họ tên trống hoặc chỉ có khoảng trắng | 400, lỗi full_name. |
| 5 | Mật khẩu quá yếu hoặc thiếu trường mật khẩu | 400, lỗi password. |
| 6 | Thêm role ADMIN vào request hợp lệ với email mới | 201, vai trò trong database vẫn là CUSTOMER. |
| 7 | Gọi GET thay vì POST | 405 Method Not Allowed. |
| 8 | Kiểm tra response thành công | Không chứa password hoặc password_hash. |

Đối chiếu bằng HeidiSQL:

```sql
SELECT id, full_name, email, role,
       CHAR_LENGTH(password_hash) AS hash_length
FROM users
WHERE email = 'an.test@example.com';
```

Kiểm tra bản ghi, ID tự tăng, vai trò CUSTOMER và sự tồn tại của giá trị hash (không cần hiển thị hash ra ngoài).

Các kịch bản trên là kết quả mong đợi theo code. Tài liệu không khẳng định đã chạy toàn bộ ca Postman với MySQL thật.
