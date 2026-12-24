# Luồng xác thực và tài khoản Handicraft

Phạm vi: nhánh `Thanh-Dan`, trạng thái mã nguồn tại ngày 24/12/2026. Tài liệu mô tả Register, Login, Refresh Token và Profile đã được triển khai; phần phân quyền và quản lý Admin là định hướng tiếp theo, chưa phải chức năng đã hoàn thành.

## 1. Tổng quan hệ thống

| API | Phương thức | Dữ liệu đầu vào | Kết quả thành công | Quyền truy cập |
| --- | --- | --- | --- | --- |
| `/api/auth/register/` | POST | Họ tên, email, mật khẩu | 201, thông tin tài khoản | `AllowAny` |
| `/api/auth/login/` | POST | Email, mật khẩu | 200, access, refresh, user | `AllowAny` |
| `/api/auth/refresh/` | POST | Refresh Token | 200, Access Token mới | TokenRefreshView kiểm tra Refresh Token |
| `/api/auth/profile/` | GET | Access Token trong Authorization Header | 200, thông tin cá nhân | `IsAuthenticated` |

```text
Postman (HTTP Request)
    -> config/urls.py: api/auth/
    -> apps/accounts/urls.py: register/, login/, refresh/, profile/
    -> DRF Authentication / Permission (tùy View)
    -> View -> Serializer / Django Authentication / Simple JWT
    -> Django ORM -> MySQL (users)
    -> HTTP Response (JSON)
```

| File | Trách nhiệm |
| --- | --- |
| [config/settings.py](../config/settings.py) | Cấu hình model tài khoản, MySQL, JWTAuthentication và thời hạn token. |
| [config/urls.py](../config/urls.py) | Định tuyến gốc `/api/auth/`. |
| [apps/accounts/urls.py](../apps/accounts/urls.py) | Ánh xạ từng endpoint đến View. |
| [apps/accounts/views.py](../apps/accounts/views.py) | Hàm `register()`, `login()`, `profile()`; điều phối xử lý, trả HTTP response. |
| [apps/accounts/serializers.py](../apps/accounts/serializers.py) | Kiểm tra input, gọi manager hoặc xác thực, chuyển model thành output. |
| [apps/accounts/models.py](../apps/accounts/models.py) | User Django, UserManager, ánh xạ database và chuyển đổi sang domain user. |
| [apps/accounts/user.py](../apps/accounts/user.py) | AbcUser, User, Customer, Admin, UserRole và hành vi phân quyền nghiệp vụ. |
| [database/handicraft.sql](../database/handicraft.sql) | Schema MySQL ban đầu, trong đó có bảng users. |

## 2. Model, database và cơ chế kết nối Django

```python
AUTH_USER_MODEL = "accounts.User"
```

Khi Django gọi `get_user_model()`, nó nhận lớp `apps.accounts.models.User`, không phải `User` nghiệp vụ trong `user.py`.

```python
class UserManager(BaseUserManager):
    # create_user() do nhóm triển khai
    ...

class User(AbstractBaseUser):
    objects = UserManager()
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        db_table = "users"
        managed = False
```

Đây là ví dụ rút gọn cấu trúc hiện tại, không dùng thay thế file model thật. `objects` gắn UserManager với User. `User._default_manager` hiện trỏ đến manager đó. `BaseUserManager` cung cấp `normalize_email()` và `get_by_natural_key()`. Manager chuyển tiếp các thao tác như `get()` và `filter()` tới QuerySet. `AbstractBaseUser` cung cấp `set_password()` và `check_password()`.

| Thuộc tính Django User | Cột MySQL | Ghi chú |
| --- | --- | --- |
| `id` | `id` | Khóa chính, MySQL tự tăng |
| `full_name` | `full_name` | Họ tên |
| `email` | `email` | Định danh đăng nhập, UNIQUE |
| `password` | `password_hash` | Giá trị đã băm, không phải mật khẩu gốc |
| `role` | `role` | `CUSTOMER` hoặc `ADMIN` |

`managed = False` nghĩa là Django không quản lý vòng đời schema của bảng users qua migration; ORM vẫn truy vấn và lưu bình thường. `last_login = None` và `is_staff = False` hiện không ánh xạ thêm cột. Model chưa có `PermissionsMixin`, trường `is_active` lưu DB hoặc `create_superuser()`.

Lớp domain `Customer`/`Admin` không được tạo trong `create_user()` nữa. `to_domain_user()` vẫn được giữ cho nghiệp vụ phân quyền sau này. Tài liệu này phản ánh phiên bản mới hơn phần mô tả đăng ký có Customer trung gian trong các tài liệu cũ.

## 3. HTTP Request và các thành phần trong DRF

`@api_view` tiếp nhận request thông qua lớp `Request` của DRF, bao bọc Django HttpRequest.

| Thuộc tính | Dữ liệu | Nơi nhập trong Postman |
| --- | --- | --- |
| `request.method` | GET, POST, PATCH... | Ô chọn phương thức |
| `request.data` | Body đã phân tích (ví dụ JSON) | Body -> raw -> JSON |
| `request.headers` | HTTP headers, ví dụ Content-Type/Authorization | Headers, Authorization |
| `request.query_params` | Các tham số URL sau dấu `?` | Params |
| `request.user` | Đối tượng người dùng do authentication cung cấp | Không gửi trực tiếp; xác định qua token |
| `request.auth` | Thông tin xác thực; với JWT hợp lệ là token đã kiểm tra | Authorization |

Ví dụ `GET /api/auth/profile/?demo=123` có `request.query_params.get("demo") == "123"`. Profile hiện không dùng tham số này. Body GET không cần gửi. Authorization sử dụng `Bearer <access_token>`; Postman có thể tự thêm tiền tố Bearer. Không gửi token trong query string.

Với Register/Login gửi No Auth, `request.user` thường là `AnonymousUser`, `request.auth` là `None`. Với Profile hợp lệ, `request.user` là instance Django User. `AllowAny` cho phép truy cập không cần xác thực nhưng không tắt authentication mặc định: header JWT sai vẫn có thể bị từ chối trước View. TokenRefreshView của Simple JWT tự cấu hình không dùng JWTAuthentication mặc định và kiểm tra refresh token trong Body.

## 4. Register — đăng ký tài khoản

### 4.1. Request và response

`POST http://127.0.0.1:8000/api/auth/register/`, No Auth, Content-Type: application/json.

```json
{
    "full_name": "Nguyen Van An",
    "email": "an.test@example.com",
    "password": "Example123!New"
}
```

Đây là dữ liệu minh họa; dùng email chưa được đăng ký và mật khẩu thử nghiệm. Thành công trả HTTP 201:

```json
{
    "message": "Đăng ký tài khoản thành công.",
    "user": {
        "id": 6,
        "full_name": "Nguyen Van An",
        "email": "an.test@example.com",
        "role": "CUSTOMER"
    }
}
```

ID do database cấp, không nhất thiết bằng 6. Không trả mật khẩu hoặc token khi đăng ký.

### 4.2. Luồng gọi phương thức

```text
apps/accounts/views.py: register(request)
    -> RegisterSerializer(data=request.data)
    -> serializer.is_valid()
         -> kiểm tra từng field (required, blank, format, length)
         -> validate_email(value)
              -> normalize_email(value)
              -> User.objects.filter(email__iexact=...).exists() [SELECT]
         -> validate(attrs)
              -> User tạm trong bộ nhớ
              -> validate_password(password, user=temporary_user)
    -> serializer.save()
         -> RegisterSerializer.create(validated_data)
              -> transaction.atomic()
              -> User.objects.create_user(...)
                   -> kiểm tra dữ liệu cơ bản, strip(), normalize_email()
                   -> self.model(..., role=UserRole.CUSTOMER.value)
                   -> user_record.set_password(password)
                   -> user_record.save(using=self._db) [INSERT]
    -> UserSerializer(user_record).data
    -> Response(..., HTTP 201)
```

- `serializer.is_valid()` kiểm tra dữ liệu; lỗi trả HTTP 400. `attrs` là các giá trị sau kiểm tra từng trường ở bước `validate()`.
- `validated_data` là dictionary hợp lệ sau `is_valid()`. `serializer.save()` tự gọi `create(validated_data)` trong trường hợp tạo mới.
- `self.model` là lớp Django User được manager gắn vào. Khởi tạo `self.model()` chưa lưu DB. `set_password()` băm mật khẩu; `save()` ghi bản ghi.
- `UserManager` kiểm tra tối thiểu để hỗ trợ cả các nơi gọi không qua serializer. Kiểm tra đầy đủ dữ liệu API nằm ở RegisterSerializer.
- Role được gán cứng `CUSTOMER`, client không thể tự tạo tài khoản ADMIN thông qua API đăng ký.

### 4.3. Vì sao kiểm tra email tồn tại cả ở validate_email() và create()?

Lần đầu từ chối email đã tồn tại trước INSERT. Hai request đồng thời có thể cùng vượt qua lần kiểm tra đó. Ràng buộc UNIQUE ở MySQL là lớp bảo vệ cuối cùng. Khi phát sinh `IntegrityError`, code thoát `transaction.atomic()` trước khi truy vấn lại email; nếu tìm thấy email trùng, trả ValidationError cho field email, còn lỗi toàn vẹn khác được ném lại. Truy vấn lần hai chỉ xuất hiện ở nhánh ngoại lệ. Không coi việc kiểm tra lại là thay thế UNIQUE hay là bảo đảm tuyệt đối phân loại mọi IntegrityError.

`filter()` trả QuerySet; `exists()` trả bool và thực hiện truy vấn nếu cần. `email__iexact` là lookup đối sánh không phân biệt hoa thường theo Django/backend. Có thể tái sử dụng truy vấn qua một helper nếu muốn refactor, nhưng vẫn cần hai thời điểm kiểm tra.

## 5. Login — xác thực và cấp token

### 5.1. Request và response

`POST http://127.0.0.1:8000/api/auth/login/`, No Auth, Body raw JSON:

```json
{
    "email": "an.test@example.com",
    "password": "Example123!New"
}
```

Thành công HTTP 200:

```json
{
    "message": "Đăng nhập thành công.",
    "access": "<access_token>",
    "refresh": "<refresh_token>",
    "user": {
        "id": 6,
        "full_name": "Nguyen Van An",
        "email": "an.test@example.com",
        "role": "CUSTOMER"
    }
}
```

### 5.2. Luồng gọi phương thức

```text
apps/accounts/views.py: login(request)
    -> LoginSerializer(data=request.data, context={"request": request})
    -> serializer.is_valid()
         -> kiểm tra email/password
         -> LoginSerializer.validate(attrs)
              -> authenticate(request=..., username=email, password=password)
              -> ModelBackend.authenticate()
              -> UserModel._default_manager.get_by_natural_key(username)
              -> get(email=username) [SELECT users]
              -> user.check_password(password)
              -> user_can_authenticate(user)
              -> trả Django User hoặc None
              -> attrs["user"] = user_record (nếu thành công)
    -> serializer.validated_data["user"]
    -> RefreshToken.for_user(user_record)
    -> refresh_token.access_token
    -> UserSerializer(user_record).data
    -> Response(..., HTTP 200)
```

### 5.3. authenticate() liên kết với models.py như thế nào?

`authenticate()` thuộc `django.contrib.auth`, gọi backend mặc định `ModelBackend`. Backend sử dụng `get_user_model()` để biết `AUTH_USER_MODEL = "accounts.User"` và truy cập `_default_manager`. Manager là `UserManager` kế thừa `BaseUserManager`, nên có sẵn phương thức sau:

```python
def get_by_natural_key(self, username):
    return self.get(**{self.model.USERNAME_FIELD: username})
```

Với `USERNAME_FIELD = "email"`, phép gọi tương đương `User.objects.get(email=username)`. Sau đó backend gọi `check_password()` của AbstractBaseUser để xác minh mật khẩu băm và kiểm tra trạng thái tài khoản. Trong trường hợp cần nâng cấp định dạng hash, check_password cũng có thể cập nhật mật khẩu đã băm; không phải thao tác login luôn chỉ đọc. Chúng ta không tự viết thuật toán băm hay xác minh mật khẩu.

`authenticate()` trả User Django hoặc None. Việc gọi hàm không tự đăng nhập bằng Django Session, cũng không tự gán `request.user`. `attrs["user"]` chỉ đưa kết quả xác thực vào dữ liệu hợp lệ của LoginSerializer để chính Login View lấy và tạo token. Đăng nhập sai hiện trả HTTP 400, `non_field_errors`, vì code dùng `serializers.ValidationError` trong `validate()`.

Login dùng trực tiếp lớp `RefreshToken` của Simple JWT; không gọi `TokenRefreshView`, `TokenRefreshSerializer` hoặc `TokenObtainPairView`.

## 6. JWT và Refresh Token

### 6.1. Cấu hình hiện tại

```python
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": False,
}
```

| Token | Mục đích | Thời hạn |
| --- | --- | --- |
| Access Token | Truy cập API được bảo vệ | 30 phút |
| Refresh Token | Xin Access Token mới | 7 ngày từ lúc cấp |

Hai loại token đều là JWT được ký, chứa thông tin như `token_type`, `user_id`, `iat`, `exp`, `jti`. Payload không mặc nhiên được mã hóa bảo mật, không đưa mật khẩu hoặc dữ liệu bí mật vào payload. Backend kiểm tra chữ ký, loại token, thời hạn và người dùng tương ứng.

### 6.2. API refresh

Trong `apps/accounts/urls.py`:

```python
path("refresh/", TokenRefreshView.as_view(), name="refresh")
```

`as_view()` chuyển class View thành callable cho URL dispatcher. Simple JWT cung cấp sẵn View, TokenRefreshSerializer và xử lý token. Không phải tự tạo View hoặc Serializer riêng.

`POST http://127.0.0.1:8000/api/auth/refresh/`, No Auth:

```json
{
    "refresh": "<refresh_token>"
}
```

```text
URL -> TokenRefreshView (TokenViewBase)
    -> TokenRefreshSerializer(data=request.data)
    -> validate(attrs)
         -> self.token_class(attrs["refresh"]) = RefreshToken(token_cu)
         -> xác minh token cũ (khác RefreshToken.for_user trong Login)
         -> get_user_model().objects.get(...) [SELECT users]
         -> kiểm tra quy tắc xác thực người dùng
         -> refresh.access_token
    -> HTTP 200, {"access": "<new_access_token>"}
```

Vì rotate=False, refresh token vẫn giữ hạn ban đầu; access token mới có hạn 30 phút. Token cũ chưa hết hạn không tự bị vô hiệu hóa do refresh. Không cần đợi access token hết hạn mới gọi refresh. Token lỗi/hết hạn thường trả HTTP 401, thiếu trường refresh trả HTTP 400. Code thư viện 5.5.1 hiện truy vấn user ở bước refresh; nên kiểm thử riêng trường hợp tài khoản đã bị xóa và xử lý nếu thư viện không trả lỗi phù hợp.

### 6.3. Lưu token và tự động refresh

Với cấu hình hiện tại, JWT không được lưu trong bảng users, Django Session hoặc bảng blacklist. Token được cấp qua response; client giữ token và gửi ở request tiếp theo. Postman có thể dùng biến environment cục bộ/vault, không chia sẻ hoặc commit token. Khi có frontend, client có thể refresh trước khi hết hạn hoặc khi API trả 401 do access token hết hạn, cập nhật token rồi thử lại request một lần. Tránh vòng lặp refresh hoặc nhiều refresh đồng thời; refresh thất bại do token không hợp lệ/hết hạn thì đăng nhập lại. Không cần backend định kỳ cấp token.

Hiện chưa thu hồi token khi đăng xuất; xóa token ở client không làm token đã bị sao chép mất hiệu lực. Trong ứng dụng thực tế cần HTTPS, cơ chế lưu token an toàn và cân nhắc blacklist/rotation. Không in password, raw token hoặc Authorization header vào log.

## 7. Profile — lấy thông tin người dùng hiện tại

`GET http://127.0.0.1:8000/api/auth/profile/`, Authorization -> Bearer Token -> dán Access Token; không có Body.

```python
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def profile(request):
    user_record = request.user
    serializer = UserSerializer(user_record)
    return Response(serializer.data, status=status.HTTP_200_OK)
```

```text
Postman: Authorization: Bearer <access_token>
    -> config/urls.py -> apps/accounts/urls.py
    -> DRF perform_authentication()
       -> JWTAuthentication.authenticate(request)
          -> get_header()/get_raw_token()
          -> get_validated_token(raw_token)
          -> get_user(validated_token)
             -> User.objects.get(id=user_id) [SELECT users]
          -> trả (user, validated_token)
       -> request.user, request.auth
    -> IsAuthenticated kiểm tra người dùng đã xác thực
    -> profile(request)
       -> UserSerializer(request.user).data
    -> HTTP 200
```

`IsAuthenticated` chỉ kiểm tra trạng thái xác thực của request, không tự truy vấn người dùng. `UserSerializer(instance)` chuyển đối tượng thành dữ liệu trả về, không cần `is_valid()` vì đây không phải input validation. Truy cập `serializer.data` trả dữ liệu, không bao gồm password_hash.

```json
{
    "id": 6,
    "full_name": "Nguyen Van An",
    "email": "an.test@example.com",
    "role": "CUSTOMER"
}
```

**Login và Profile là hai request độc lập.** User A từ `authenticate()` không được lưu trong bộ nhớ để chuyển cho Profile. `attrs["user"]` chỉ sử dụng trong LoginSerializer/Login View. Access Token liên kết hai luồng; JWTAuthentication truy vấn lại User B từ cùng bản ghi DB. Khởi động lại server không tự làm token hết hạn nếu signing key, cấu hình, token và tài khoản vẫn hợp lệ.

## 8. Tổng hợp các điểm giao tiếp database

| Chức năng | Hàm trực tiếp/gián tiếp | Tác động MySQL |
| --- | --- | --- |
| Register | `filter().exists()`, `create_user()`, `save()` | SELECT kiểm tra email, INSERT users nếu hợp lệ |
| Login | `authenticate()` -> `ModelBackend` -> `get_by_natural_key()` -> `get()` | SELECT users; xác minh password, có thể cập nhật hash nếu cần |
| Refresh | `TokenRefreshSerializer.validate()` -> `get_user_model().objects.get()` | SELECT users; cấp token trong bộ nhớ |
| Profile | `JWTAuthentication.get_user()` -> `objects.get()` | SELECT users, không cần truy vấn User thêm trong View |

## 9. Checklist kiểm thử Postman

| Kịch bản | Kết quả dự kiến |
| --- | --- |
| Register dữ liệu hợp lệ | 201, role CUSTOMER, không có password/token |
| Register email trùng (kể cả khác chữ hoa/thường) | 400, lỗi email |
| Register email sai/thiếu họ tên/mật khẩu yếu | 400, lỗi field tương ứng |
| Register truyền thêm role ADMIN | Không cấp quyền ADMIN; tài khoản tạo thành công nếu các trường hợp lệ vẫn có role CUSTOMER |
| Login đúng | 200, access + refresh + user |
| Login email chưa tồn tại/mật khẩu sai | 400, non_field_errors |
| Refresh hợp lệ với No Auth | 200, access mới, không có refresh mới |
| Refresh token sai, hết hạn hoặc gửi Access Token thay Refresh Token | 401 |
| Refresh thiếu trường refresh | 400 |
| Profile Access Token hợp lệ | 200, đúng User của token |
| Profile thiếu token, token lỗi/hết hạn, dùng Refresh Token | 401 |
| Profile gửi POST với token hợp lệ | 405 |
| Đăng nhập hai tài khoản khác nhau, dùng từng Access Token gọi Profile | Trả đúng tài khoản của từng token |
| Refresh rồi dùng access mới vào Profile | 200, cùng người dùng |

Kiểm tra read-only tại thời điểm viết tài liệu: `python manage.py check` không phát hiện lỗi; Django resolve được bốn endpoint; MySQL truy vấn được bảng users gồm 5 cột, có 1 bản ghi ADMIN và 5 bản ghi CUSTOMER. Điều này không khẳng định đã chạy lại toàn bộ Postman hoặc biết mật khẩu của Admin. Các mã HTTP trong bảng là kỳ vọng theo mã nguồn/cấu hình, cần thực hiện kiểm thử thực tế.

## 10. Tiếp theo: phân quyền và tài khoản Admin

### 10.1. Authentication và Authorization

- Authentication: xác định người gọi là ai và đã được xác thực chưa (`authenticate`, `JWTAuthentication`, `IsAuthenticated`).
- Authorization: người đó có quyền làm gì (Custom Permission, kiểm tra chủ sở hữu đối tượng).

Bảng users đã có role ADMIN/CUSTOMER, và `user.py` đã có hành vi đa hình `can_manage_catalog()` và `can_update_order_status()`. Do đó **đã đủ nền tảng để triển khai phân quyền nghiệp vụ**; không cần chờ cơ chế quên mật khẩu hay logout nâng cao mới bắt đầu Cart.

### 10.2. Admin nghiệp vụ khác Django superuser

| Admin Handicraft | Django superuser |
| --- | --- |
| `role = "ADMIN"` trong users | Hệ thống auth của Django với `is_superuser`, permissions... |
| Quản lý catalog, tồn kho, đơn hàng qua API | Có thể quản trị Django Admin site nếu cấu hình đúng |
| Có thể đăng nhập bằng API Login hiện tại nếu có mật khẩu hợp lệ | Cần model, manager, schema và Django Admin tương thích |

Không nên sử dụng `python manage.py createsuperuser` ngay vì manager/schema hiện chưa hỗ trợ `create_superuser()` và các thuộc tính quyền cần thiết. Không nhất thiết cần Django Admin site đối với đồ án Postman-only. Database đã có bản ghi ADMIN, cần xác minh thông tin đăng nhập hợp lệ trước khi tạo thêm. Nếu cần tài khoản Admin mới, đề xuất xây dựng `create_admin()` hoặc một management command nội bộ để tạo tài khoản với mật khẩu băm; không đưa role do client gửi vào public Register hoặc tạo endpoint admin công khai. Không chỉnh role tài khoản thật nếu chưa được phép.

### 10.3. Permission đề xuất (chưa triển khai)

```python
from rest_framework.permissions import BasePermission


class CanManageCatalog(BasePermission):
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False

        domain_user = request.user.to_domain_user()
        return domain_user.can_manage_catalog()
```

Tương tự tạo `CanUpdateOrderStatus`. Cần dùng role từ User đã được xác thực, không lấy role từ request.data. Khi kết nối API thực tế, kiểm tra permission ở từng endpoint và từng đối tượng cần bảo vệ; xử lý trường hợp dữ liệu role không hợp lệ theo hướng từ chối. Đối với khách hàng, Cart và Orders phải lọc theo `request.user`, không tin user_id do client cung cấp. Nếu muốn Cart chỉ dành cho Customer, bổ sung quy tắc rõ ràng và thống nhất với nhóm.

| Hành động | Anonymous | Customer | Admin |
| --- | --- | --- | --- |
| Register/Login | Có | Có | Có |
| Profile | Không | Có | Có |
| Xem catalog đang bán | Có (đề xuất) | Có | Có |
| Tạo/sửa sản phẩm, tồn kho | Không | Không | Có |
| Quản lý giỏ và đơn cá nhân | Không | Có | Theo chính sách nhóm |
| Cập nhật trạng thái đơn | Không | Không | Có |

### 10.4. Thứ tự triển khai tiếp theo

1. Xác minh tài khoản ADMIN đã có, hoặc tạo tài khoản thử nghiệm bằng cơ chế nội bộ an toàn.
2. Xây dựng `apps/accounts/permissions.py` và kết nối `to_domain_user()` với quyền nghiệp vụ; kiểm thử Anonymous (401), Customer bị từ chối (403), Admin được phép (thành công) trên endpoint được bảo vệ hợp lệ.
3. Thống nhất Catalog với thành viên 2 để dùng cùng model Product, StockItem, role và schema MySQL; không import nhầm app label/định nghĩa role từ nhánh Phat-Dat.
4. Triển khai Cart với quyền truy cập và kiểm tra chủ sở hữu; sau đó tích hợp Orders.
5. Bổ sung test tự động, cập nhật profile, đổi mật khẩu, logout/thu hồi token theo phạm vi đồ án. Xác thực email, quên mật khẩu và Django Admin site là các phần có thể cân nhắc sau.

Tóm lại, xác thực nền tảng đã xây dựng đủ để bắt đầu phân quyền. Accounts chưa hoàn chỉnh về quản trị vòng đời tài khoản và bảo mật sản xuất, nhưng không cần triển khai tất cả trước khi phát triển Cart.

## 11. Tài liệu liên quan

- [accounts-design-and-qa.md](accounts-design-and-qa.md)
- [accounts-domain-user.md](accounts-domain-user.md)
- [accounts-registration-flow.md](accounts-registration-flow.md)
- [handmade-shop-database.md](handmade-shop-database.md)

Các tài liệu trước đó có thể còn mô tả Customer trung gian hoặc trạng thái chưa triển khai Login/Profile. Khi khác nhau, đối chiếu mã nguồn hiện tại và tài liệu này.
