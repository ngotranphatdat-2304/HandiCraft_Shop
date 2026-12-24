# Thiết kế app accounts và hỏi đáp Django

Handicraft là dự án REST API Django REST Framework dùng MySQL. Postman là công cụ thử API. Tài liệu này ghi lại cách thiết kế tài khoản, những câu hỏi đã trao đổi khi viết code và cách kiểm tra từng bước.

Các bước cài Django, kết nối MySQL và xử lý lỗi phiên bản đã có trong [django-mysql-setup.md](django-mysql-setup.md). Cấu trúc tám bảng, dữ liệu mẫu và các tình huống nghiệp vụ có trong [handmade-shop-database.md](handmade-shop-database.md).

## 1. Cấu trúc dự án

| Thành phần | Trách nhiệm | Bảng liên quan |
| --- | --- | --- |
| `config` | Cấu hình Django, kết nối database và URL gốc. | — |
| `accounts` | Tài khoản, đăng ký, xác thực và quyền theo vai trò. | `users` |
| `catalog` | Danh mục, sản phẩm và tồn kho. | `categories`, `products`, `stock_items` |
| `carts` | Giỏ của từng khách hàng và các dòng sản phẩm, gồm yêu cầu đặt làm. | `carts`, `cart_items` |
| `orders` | Checkout, lịch sử đơn, cập nhật trạng thái và hoàn tồn khi hủy đủ điều kiện. | `orders`, `order_items` |

Trong thiết kế checkout, `orders` điều phối việc tạo đơn, ghi lại tên và giá tại thời điểm mua, trừ tồn và dọn giỏ trong cùng một giao dịch. `accounts` cung cấp danh tính và quyền của người thực hiện. `catalog` cung cấp dữ liệu và tồn của sản phẩm. `orders` quyết định một đơn cụ thể có được chuyển trạng thái hay không.

| Câu hỏi về bộ khung Django | Trả lời |
| --- | --- |
| `django-admin` và `python -m django` có giống nhau không? | Cả hai gọi công cụ dòng lệnh Django. Khi cùng dùng Django trong `.venv` và cùng tham số, kết quả tương đương. Handicraft dùng `django-admin` theo mẫu giảng viên. |
| Dấu `.` trong `django-admin startproject config .` có tác dụng gì? | Django tạo `manage.py` ở thư mục hiện tại và tạo package `config` bên cạnh. |
| `startapp` tạo nhiều file để làm gì? | Mỗi app có bộ khung chung như `apps.py`, `models.py`, `views.py`, `admin.py`, `tests.py` và `migrations/`. Chia app theo nghiệp vụ giúp tìm code dễ hơn. |
| Các file trong `config` phụ trách gì? | `settings.py` giữ cấu hình, `urls.py` định tuyến, `wsgi.py` và `asgi.py` cung cấp điểm vào cho máy chủ WSGI và ASGI. `__init__.py` đánh dấu package Python. |
| `ENGINE` và `NAME` trong `DATABASES` có ý nghĩa gì? | `ENGINE` chọn backend `django.db.backends.mysql`. `NAME` chọn database `handmade_shop`. Driver `mysqlclient` kết nối Django với MySQL. |

## 2. Thiết kế tài khoản ở hai lớp

| File | Đối tượng | Công việc |
| --- | --- | --- |
| [apps/accounts/user.py](../apps/accounts/user.py) | `AbcUser`, `User`, `Customer`, `Admin`, `UserRole` | Biểu diễn tài khoản bằng Python thuần. Xử lý họ tên và email trống, xác định vai trò và quyền nghiệp vụ. |
| [apps/accounts/models.py](../apps/accounts/models.py) | `User` kế thừa `AbstractBaseUser`, `UserManager` kế thừa `BaseUserManager` | Ánh xạ bảng `users`, truy vấn, băm mật khẩu và lưu bản ghi qua Django ORM. |
| Serializer và lớp phân quyền DRF khi triển khai API | Dữ liệu đầu vào, đầu ra và quyền của từng endpoint | Kiểm tra định dạng email, chính sách mật khẩu và điều kiện truy cập. Áp dụng quy tắc vai trò dựa trên tài khoản đã xác thực. |

Hai lớp `User` nằm ở hai module. Trong `models.py`, `from .user import User as DomainUser` đặt bí danh cho lớp Python thuần để dùng làm kiểu trả về của `to_domain_user()`.

MySQL lưu cả hai vai trò trong cùng bảng `users`. Các đối tượng `Customer` và `Admin` được tạo trong Python để thể hiện hành vi. Khi áp dụng quyền cho API, vai trò lấy từ bản ghi của người dùng đã xác thực. Luồng đăng ký công khai tạo `Customer` và gán `CUSTOMER` ở phía server.

### Bốn tính chất OOP trong `user.py`

| Tính chất | Cách thực hiện |
| --- | --- |
| Đóng gói | `User` giữ `__full_name` và `__email`, cung cấp thuộc tính chỉ đọc `full_name` và `email`. Constructor bỏ khoảng trắng hai đầu và báo `ValueError` nếu dữ liệu trống. |
| Kế thừa | `Customer` và `Admin` dùng chung constructor và thuộc tính từ `User`. `User` kế thừa giao diện của `AbcUser`. |
| Trừu tượng | `AbcUser` quy định thuộc tính `role` và hai phương thức quyền cần được triển khai. Để tạo tài khoản nghiệp vụ, dùng lớp cụ thể `Customer` hoặc `Admin`. |
| Đa hình | Cùng lời gọi `can_manage_catalog()` hoặc `can_update_order_status()` trả `False` với `Customer` và `True` với `Admin` theo thiết kế hiện tại. |

### Có cần thuộc tính private và getter không?

Python cho phép đọc thuộc tính công khai trực tiếp. Trong bài thực hành, `__full_name` và `__email` minh họa đóng gói. Dấu gạch dưới kép kích hoạt cơ chế đổi tên thuộc tính của Python để hạn chế trùng tên khi kế thừa. Getter `get_email()` và `@property` đều đọc dữ liệu qua một phương thức. Bản hiện tại dùng property cho cả họ tên và email để gọi thống nhất bằng `user.full_name` và `user.email`.

Property thiếu setter chặn phép gán thông thường qua tên công khai. Quyền xem email qua API do serializer và phân quyền quyết định.

### Vì sao `role` vừa dùng `def` vừa là thuộc tính?

Một phương thức có `@property` được truy cập bằng cú pháp thuộc tính. Khi đọc `user.role`, Python gọi phần triển khai tương ứng ở lớp con. `Customer.role` trả `UserRole.CUSTOMER` và `Admin.role` trả `UserRole.ADMIN`. `@property` đặt trên `@abstractmethod` ở lớp cha, còn lớp con khai báo `@property` để cung cấp giá trị. Hai phép kiểm tra quyền vẫn dùng cú pháp gọi hàm vì chúng diễn đạt hành vi.

### `user_classes[UserRole(role)]` chọn lớp như thế nào?

Giả sử tham số `role` là chuỗi `"ADMIN"`. `UserRole(role)` lấy thành viên enum `UserRole.ADMIN`. Từ điển `user_classes` dùng thành viên đó làm khóa và trả về lớp `Admin`. Dòng kế tiếp gọi lớp vừa chọn để tạo đối tượng. Nếu vai trò là `"admin"` hoặc một giá trị ngoài enum, `UserRole(role)` báo `ValueError`.

```python
from apps.accounts.user import user_from_role

user = user_from_role(
    full_name="Nguyễn Thị Lan",
    email="lan@example.com",
    role="ADMIN",
)

print(type(user).__name__)            # Admin
print(user.full_name)                 # Nguyễn Thị Lan
print(user.email)                     # lan@example.com
print(user.role.value)                # ADMIN
print(user.can_manage_catalog())      # True
print(user.can_update_order_status()) # True
```

### Có nên tự viết toàn bộ model và xác thực không?

Python thuần phù hợp để luyện `__init__`, getter, duyệt danh sách và bốn tính chất OOP. Khi nối database và xác thực, Handicraft dùng Django ORM và các phương thức mật khẩu có sẵn. Một hàm tìm theo email trên danh sách là bài tập Python hữu ích. Truy vấn thực tế dùng `User.objects.get(email=...)` để MySQL tìm bản ghi.

## 3. Ánh xạ model Django sang MySQL

| Trường Django | Cột trong `users` | Ý nghĩa |
| --- | --- | --- |
| `id` | `id` | Khóa chính tự tăng do MySQL cấp. |
| `full_name` | `full_name` | Họ tên tài khoản. |
| `email` | `email` | Email duy nhất, dùng làm định danh đăng nhập. |
| `password` | `password_hash` | Giá trị đã băm. `db_column="password_hash"` ánh xạ tên trường Python sang tên cột. |
| `role` | `role` | Chuỗi `CUSTOMER` hoặc `ADMIN`. `User.Role` dùng giá trị từ enum `UserRole` và thêm nhãn hiển thị. |

Model và lớp nghiệp vụ có thể chứa các trường khác nhau. Ví dụ, `id` và `password` phục vụ lưu trữ và xác thực. Đối tượng nghiệp vụ hiện nhận ba giá trị `full_name`, `email` và `role`.

| Câu hỏi về model | Trả lời |
| --- | --- |
| `AbstractBaseUser` cung cấp gì? | Nó kế thừa `models.Model` và bổ sung hành vi tài khoản như `set_password()`, `check_password()` và `get_username()`. |
| Vì sao model Django không viết `__init__`? | Django cung cấp constructor từ `models.Model`. Bạn truyền các tên trường làm đối số, ví dụ `User(email=..., full_name=...)`. Constructor tạo đối tượng trong bộ nhớ. |
| `class Meta` có ý nghĩa gì? | `db_table = "users"` chọn bảng có sẵn, thay cho tên mặc định `accounts_user`. `managed = False` để SQL quản lý cấu trúc bảng, còn ORM vẫn đọc và ghi dữ liệu. `Meta` của lớp con khai báo tùy chọn riêng cho model đó. |
| Vì sao có `last_login = None`? | `AbstractBaseUser` có trường `last_login`, còn schema hiện tại chưa có cột tương ứng. Model đặt `None` để bỏ trường kế thừa đó khỏi ánh xạ. |
| `USERNAME_FIELD = "email"` làm gì? | Cho Django Auth biết trường dùng để tìm tài khoản khi xác thực. |
| `REQUIRED_FIELDS = ["full_name"]` làm gì? | Khai báo trường bổ sung mà lệnh `createsuperuser` sẽ hỏi. Kiểm tra dữ liệu đăng ký qua API thuộc serializer. |
| `BaseUserManager` có sẵn `create_user()` và `create_superuser()` không? | Nó cung cấp các hàm hỗ trợ như `normalize_email()` và `get_by_natural_key()`. Manager cụ thể của Django có cả hai hàm tạo tài khoản. Manager của Handicraft hiện triển khai `create_user()`. |
| `objects = UserManager()` có tác dụng gì? | Gắn manager vào model `User`, cho phép gọi `User.objects.create_user(...)` và các phương thức truy vấn kế thừa như `get()` hay `filter()`. |
| `self.model` đến từ đâu? | `BaseManager` khởi tạo thuộc tính này. Khi liên kết manager với class `User`, Django gán lớp đó vào `self.model`. Gọi `self.model(...)` tạo instance của model mà manager quản lý. |
| `self._db` đến từ đâu? | Đây là thuộc tính của manager được khởi tạo trong `BaseManager`. Giá trị mặc định là `None`. `db_manager("default")` tạo manager có alias đã chọn. Trong cấu hình hiện tại, Django dùng alias `default` trỏ đến MySQL. |

Chuỗi kế thừa của manager gồm `UserManager` → `BaseUserManager` → `Manager` → `BaseManagerFromQuerySet` → `BaseManager`. Có thể tìm các lớp nền trong `django/contrib/auth/base_user.py` và `django/db/models/manager.py` bên dưới thư mục `.venv/Lib/site-packages`. [Tài liệu Django về custom user](https://docs.djangoproject.com/en/5.2/topics/auth/customizing/) · [Tài liệu Django về manager](https://docs.djangoproject.com/en/5.2/topics/db/managers/)

## 4. Hai luồng tạo và đọc tài khoản

### Tạo tài khoản bằng `UserManager.create_user()`

1. Kiểm tra mật khẩu có giá trị.
2. Tạo `Customer(full_name=..., email=...)` để áp dụng quy tắc họ tên và email của `user.py`.
3. Gọi `normalize_email(customer.email)` để chuyển tên miền về chữ thường. Ví dụ, `An@EXAMPLE.COM` thành `An@example.com`. Phần trước dấu `@` giữ nguyên.
4. Tạo đối tượng Django bằng `self.model(...)`. `customer.role` là thành viên enum `UserRole.CUSTOMER`, còn `customer.role.value` là chuỗi `"CUSTOMER"` dùng để lưu.
5. Gọi `set_password(password)` để băm mật khẩu vào trường `password` trong bộ nhớ.
6. Gọi `user_record.save(using=self._db)`. Với bản ghi mới chưa có `id`, Django thực hiện `INSERT` vào `handmade_shop.users` và điền lại `id` khi lưu thành công. Giá trị mật khẩu đã băm được ghi vào cột `password_hash`.
7. Trả về đối tượng model Django vừa lưu.

### Đọc bản ghi và dùng hành vi nghiệp vụ

1. `get_user_model()` lấy **lớp** model đang được Django Auth dùng, theo `AUTH_USER_MODEL`.
2. `User.objects.get(email=...)` truy vấn MySQL và trả một **đối tượng** của lớp đó. Dữ liệu không khớp báo `DoesNotExist`. Nhiều dòng khớp báo `MultipleObjectsReturned`. Gọi `get()` trống yêu cầu cả truy vấn chỉ có đúng một kết quả.
3. `user_record.to_domain_user()` gọi phương thức có trên lớp `apps.accounts.models.User`. Nó lấy họ tên, email và vai trò đã đọc rồi gọi `user_from_role()`.
4. Đối tượng `Customer` hoặc `Admin` trả về dùng để kiểm tra quyền. Bước chuyển đổi thực hiện trong bộ nhớ.

### Có thể thêm tài khoản bằng Django Admin không?

Django Admin có thể dựng form từ các trường model sau khi model và cấu hình admin được đăng ký. Các trường trên form còn phụ thuộc cấu hình form và quyền của người đăng nhập. Trong Handicraft hiện có route `/admin/`, file `apps/accounts/admin.py` chưa đăng ký model, và model đặt `is_staff = False`. Vai trò nghiệp vụ `ADMIN` được dùng cho quyền API. Để thêm tài khoản qua Django Admin, cần cấu hình quyền staff, đăng ký model và dùng form tạo tài khoản gọi `set_password()` khi lưu. [Tài liệu Django Admin](https://docs.djangoproject.com/en/5.2/ref/contrib/admin/)

## 5. Trạng thái và cách kiểm thử

Code `user.py` và `models.py` đã có theo thiết kế. Khi kiểm tra cấu hình hiện tại, `django-admin check` báo thành công và `get_user_model()` trả `auth.User` với bảng `auth_user`. Để Django Auth dùng model mới, thêm `"apps.accounts.apps.AccountsConfig",` vào `INSTALLED_APPS` trong [config/settings.py](../config/settings.py), rồi thêm dòng sau bên ngoài danh sách.

```python
AUTH_USER_MODEL = "accounts.User"
```

Chốt thiết lập trên trước lần áp dụng migration đầu tiên có liên quan đến model người dùng. Với bảng `users` đã được tạo bằng SQL, phép thử đọc bên dưới có thể chạy trước `migrate`. [Tài liệu Django về cấu hình model tài khoản](https://docs.djangoproject.com/en/5.2/topics/auth/customizing/#substituting-a-custom-user-model)

Từ `D:\Python\Handicraft` với `.venv` đã kích hoạt, chạy hai lệnh sau.

```powershell
django-admin check --settings=config.settings --pythonpath=.
django-admin shell --settings=config.settings --pythonpath=.
```

Nhập từng dòng trong dấu nhắc `>>>`. Ví dụ dùng tài khoản quản trị có trong [AddData.sql](../database/AddData.sql).

```python
from django.contrib.auth import get_user_model

User = get_user_model()
print(User._meta.label, User._meta.db_table)  # accounts.User users

user_record = User.objects.get(email="admin@handmade.example")
domain_user = user_record.to_domain_user()

print(type(domain_user).__name__)            # Admin
print(domain_user.can_manage_catalog())      # True
print(domain_user.can_update_order_status()) # True
```

| Kết quả | Cách đọc |
| --- | --- |
| `auth.User auth_user` | Django Auth đang dùng model mặc định. Kiểm tra thiết lập `INSTALLED_APPS` và `AUTH_USER_MODEL`. |
| `accounts.User users` và `Admin` | Django đã dùng đúng model, đọc được tài khoản mẫu và chuyển sang đúng lớp nghiệp vụ. |
| `DoesNotExist` khi tìm email mẫu | Truy vấn chạy nhưng bảng hiện chưa có tài khoản đó. Kiểm tra dữ liệu mẫu trong HeidiSQL. |

Sau phép thử đọc, mốc tiếp theo là thử `create_user()` với tài khoản kiểm thử. Kiểm tra `role` là `CUSTOMER` và `check_password()` trả `True` với mật khẩu đã dùng. Khi nối vào DRF, thiết kế API đã thảo luận gồm `POST /api/auth/register/`, `POST /api/auth/login/` và `GET /api/auth/me/`. Phương án Simple JWT bổ sung `POST /api/auth/refresh/` để làm mới access token. Các endpoint này là thiết kế cho bước triển khai tiếp theo.
