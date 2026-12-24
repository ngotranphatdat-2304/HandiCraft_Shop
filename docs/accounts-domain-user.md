# Vai trò của `user.py` và Django User Model

Tài liệu giải thích thiết kế tài khoản trên nhánh `Thanh-Dan` của dự án Handicraft, đặc biệt là lý do tồn tại hai lớp `User` trong [user.py](../apps/accounts/user.py) và [models.py](../apps/accounts/models.py).

## 1. Nếu Django Model tạo được User thì tại sao cần `user.py`?

Xét riêng chức năng đăng ký, lưu tài khoản, băm mật khẩu và truy vấn database, Django Model có thể thực hiện mà không cần `user.py`. Django không bắt buộc có file này.

Nhóm lựa chọn tách hai lớp để phân biệt trách nhiệm nghiệp vụ và trách nhiệm lưu trữ dữ liệu.

| Tiêu chí | `user.py` | `models.py` |
| --- | --- | --- |
| Vai trò | Biểu diễn đối tượng nghiệp vụ (domain object) | Biểu diễn bản ghi và ánh xạ database (ORM model) |
| Phụ thuộc Django | Không | Có |
| Truy vấn và lưu MySQL | Không | Có |
| Biểu diễn Customer/Admin | Hai lớp kế thừa `User` | Một thuộc tính `role` trong cùng bảng `users` |
| Trách nhiệm | Kiểm tra dữ liệu cơ bản và thể hiện hành vi theo vai trò | Quản lý dữ liệu tài khoản, băm mật khẩu và lưu bản ghi |

```text
user.py (nghiệp vụ)                 models.py (lưu trữ)

      AbcUser                        AbstractBaseUser (Django)
         |                                      |
        User                                   User
       /    \                                   |
 Customer   Admin                   UserManager / Django ORM
                                                |
                                             MySQL
                                          bảng users
```

Lớp `User` nghiệp vụ không phải là lớp cha của Django User Model. Hai lớp độc lập và được kết nối bằng các thao tác chuyển đổi đối tượng.

## 2. Các lớp và bốn tính chất OOP trong `user.py`

| Thành phần | Ý nghĩa |
| --- | --- |
| `UserRole` | Enum định nghĩa hai vai trò `CUSTOMER` và `ADMIN`. |
| `AbcUser` | Lớp trừu tượng quy định `role`, `can_manage_catalog()` và `can_update_order_status()`. |
| `User` | Chứa họ tên, email, constructor kiểm tra dữ liệu rỗng và các `@property` để đọc dữ liệu. |
| `Customer` | Kế thừa `User`; hai hành vi kiểm tra quyền quản lý đều trả về `False`. |
| `Admin` | Kế thừa `User`; hai hành vi kiểm tra quyền quản lý đều trả về `True`. |

- **Trừu tượng:** `AbcUser` định nghĩa các hành vi mà lớp cụ thể phải triển khai.
- **Đóng gói:** `__full_name` và `__email` sử dụng cơ chế name mangling của Python, được đọc thông qua `@property`. Đây không phải cơ chế bảo mật dữ liệu.
- **Kế thừa:** `Customer` và `Admin` dùng chung constructor và thuộc tính của `User`.
- **Đa hình:** cùng lời gọi `can_manage_catalog()` nhưng kết quả phụ thuộc vào đối tượng thực tế là `Customer` hay `Admin`.

`User` nghiệp vụ vẫn là lớp trừu tượng vì chưa triển khai hết các thành viên trừu tượng của `AbcUser`. Ta khởi tạo các lớp cụ thể `Customer` và `Admin`.

## 3. Ý nghĩa các dòng import trong `models.py`

```python
from .user import Customer, UserRole, user_from_role
from .user import User as DomainUser
```

### 3.1. `Customer`

Được dùng trong `UserManager.create_user()` để khởi tạo đối tượng nghiệp vụ trước khi tạo Django Model:

```python
customer = Customer(full_name=full_name, email=email)
```

Constructor loại bỏ khoảng trắng hai đầu họ tên và email, báo lỗi nếu một trong hai bị rỗng. `Customer.role` luôn trả về `UserRole.CUSTOMER`. Đối tượng này chưa đại diện cho một bản ghi đã lưu và không chứa mật khẩu.

### 3.2. `UserRole`

```python
class UserRole(StrEnum):
    CUSTOMER = "CUSTOMER"
    ADMIN = "ADMIN"
```

Enum dùng chung giúp thống nhất tên vai trò trong nghiệp vụ và Django Model. Model hiện khai báo:

```python
class Role(models.TextChoices):
    CUSTOMER = UserRole.CUSTOMER.value, "Khách hàng"
    ADMIN = UserRole.ADMIN.value, "Quản trị viên"
```

`customer.role` là thành viên enum `UserRole.CUSTOMER`, còn `customer.role.value` là chuỗi `"CUSTOMER"` dùng làm giá trị trường `role` trong model. Các choices này không thay thế việc kiểm tra quyền tại API.

### 3.3. `user_from_role`

Đây là hàm tạo đối tượng nghiệp vụ phù hợp từ họ tên, email và vai trò:

```python
def user_from_role(*, full_name: str, email: str, role: str) -> User:
    user_classes = {
        UserRole.CUSTOMER: Customer,
        UserRole.ADMIN: Admin,
    }
    user_class = user_classes[UserRole(role)]
    return user_class(full_name=full_name, email=email)
```

Nếu `role` là `"ADMIN"`, đối tượng trả về thuộc lớp `Admin`; nếu là `"CUSTOMER"`, đối tượng thuộc lớp `Customer`. Vai trò không phù hợp sẽ bị từ chối khi chuyển thành `UserRole`. Hàm không truy vấn hoặc lưu database.

### 3.4. `User as DomainUser`

Hai module có lớp cùng tên `User`. Cú pháp `as DomainUser` chỉ đặt bí danh cho lớp `User` trong `user.py` để phân biệt với lớp `User` Django đang được khai báo trong `models.py`.

```python
def to_domain_user(self) -> DomainUser:
    return user_from_role(
        full_name=self.full_name,
        email=self.email,
        role=self.role,
    )
```

`-> DomainUser` là kiểu trả về gợi ý. Đối tượng thực tế là `Customer` hoặc `Admin`, đều kế thừa lớp `User` nghiệp vụ. Phương thức này không tạo bản ghi mới và không tự đồng bộ các thay đổi của đối tượng nghiệp vụ vào MySQL.

## 4. Khi đăng ký tài khoản, hai đối tượng được tạo như thế nào?

Ví dụ request đăng ký của khách hàng tên Nguyễn Văn An. `RegisterSerializer` kiểm tra dữ liệu, sau đó gọi `User.objects.create_user()`.

```python
customer = Customer(full_name=full_name, email=email)
normalized_email = self.normalize_email(customer.email)

user_record = self.model(
    full_name=customer.full_name,
    email=normalized_email,
    role=customer.role.value,
)

user_record.set_password(password)
user_record.save(using=self._db)
return user_record
```

| Đối tượng | Lớp | Ý nghĩa |
| --- | --- | --- |
| `customer` | `Customer` trong `user.py` | Đối tượng Python kiểm tra và thể hiện dữ liệu nghiệp vụ của khách hàng. |
| `user_record` | `User` trong `models.py` | Đối tượng Django ORM ánh xạ vào bảng `users`. |

`self.model` là lớp Django Model được gắn với `UserManager` thông qua `objects = UserManager()`. Việc khởi tạo cả hai đối tượng chưa ghi dữ liệu vào MySQL. `set_password()` tạo giá trị mật khẩu đã băm trên model; `save()` mới lưu bản ghi.

```text
Request đăng ký
    -> RegisterSerializer (validation)
    -> UserManager.create_user()
    -> Customer(...)                    [user.py, trong bộ nhớ]
    -> self.model(...)                  [models.py, trong bộ nhớ]
    -> set_password()
    -> save()
    -> MySQL: một bản ghi trong users
    -> UserSerializer -> HTTP 201
```

Ví dụ bản ghi sau khi đăng ký:

| Cột | Giá trị minh họa |
| --- | --- |
| `id` | `1` (do database cấp, chỉ là ví dụ) |
| `full_name` | `Nguyễn Văn An` |
| `email` | `an@example.com` |
| `role` | `CUSTOMER` |
| `password_hash` | Giá trị mật khẩu đã băm, không phải mật khẩu gốc |

**Hai đối tượng Python, chỉ một bản ghi database.** `Customer` và `Admin` không tạo ra hai bảng riêng.

## 5. Khi nào `user.py` thực sự có giá trị?

Ví dụ nghiệp vụ quản lý danh mục, với tài khoản đã được xác thực. Nếu không sử dụng lớp nghiệp vụ, có thể kiểm tra trực tiếp từ model:

```python
if user_record.role == "ADMIN":
    print("Cho phép quản lý danh mục")
else:
    print("Không có quyền")
```

Nếu sử dụng thiết kế hiện tại:

```python
domain_user = user_record.to_domain_user()

if domain_user.can_manage_catalog():
    print("Cho phép quản lý danh mục")
else:
    print("Không có quyền")
```

Cùng một lời gọi, kết quả khác nhau tùy lớp cụ thể:

| Đối tượng | `can_manage_catalog()` | `can_update_order_status()` |
| --- | --- | --- |
| `Customer` | `False` | `False` |
| `Admin` | `True` | `True` |

Lợi ích là nơi sử dụng không cần tự kiểm tra chuỗi vai trò ở mỗi chỗ; hành vi được tập trung tại lớp nghiệp vụ. Để lợi ích này có ý nghĩa, cần kết nối nó với lớp Permission của DRF khi triển khai API. Ví dụ định hướng (chưa có trong code hiện tại):

```python
from rest_framework.permissions import BasePermission


class CanManageCatalog(BasePermission):
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False

        domain_user = request.user.to_domain_user()
        return domain_user.can_manage_catalog()
```

Permission phải sử dụng tài khoản do cơ chế xác thực cung cấp, không lấy role do client tự gửi. Khi bổ sung trạng thái khóa tài khoản hoặc quyền trên từng đối tượng, cũng cần áp dụng các kiểm tra tương ứng. Ví dụ trên chưa thay thế các quy tắc đó.

## 6. Nếu bỏ `user.py` thì sao?

Ta có thể triển khai hành vi trực tiếp trong Django Model:

```python
def can_manage_catalog(self):
    return self.role == self.Role.ADMIN
```

Với chỉ hai vai trò đơn giản, kết quả nghiệp vụ có thể tương đương, không cần chuyển đổi giữa hai đối tượng. Đây cũng là một thiết kế hợp lệ và gần với hướng tiếp cận của nhánh `Phat-Dat` (model có trường `role` và quyền được kiểm tra tại lớp DRF Permission).

| Tiêu chí | Giữ lớp nghiệp vụ riêng | Chỉ dùng Django Model |
| --- | --- | --- |
| Độ phức tạp | Nhiều lớp và thao tác chuyển đổi hơn | Đơn giản hơn |
| Phụ thuộc framework | Nghiệp vụ Python không phụ thuộc Django | Nghiệp vụ gắn với model Django |
| Kiểm thử nghiệp vụ | Có thể kiểm thử lớp Python mà không cần database | Có thể kiểm thử phương thức model, nhưng cần môi trường Django |
| Đa hình | Thể hiện qua các lớp Customer/Admin | Có thể dùng kiểm tra thuộc tính role thay thế |
| Bảo trì | Có nguy cơ lặp dữ liệu/quy tắc nếu không phân chia trách nhiệm rõ | Ít thành phần cần đồng bộ hơn |

## 7. Kết luận và định hướng

Ở thời điểm viết tài liệu, `user.py` chủ yếu được dùng để tạo `Customer` trong luồng đăng ký và cung cấp `to_domain_user()` để chuyển đổi đối tượng. Các phương thức quyền nghiệp vụ chưa được kết nối vào API Catalog và Orders trên nhánh `Thanh-Dan`.

Đề xuất giữ `user.py` để phục vụ mục tiêu học OOP và thực sự dùng các phương thức nghiệp vụ trong phân quyền API sau này. Nếu các hành vi không cần tách riêng hoặc chỉ lặp lại điều kiện kiểm tra role của Django, có thể đơn giản hóa thiết kế thay vì giữ nhiều lớp chỉ để minh họa OOP.

Tóm lại:

- `models.py`: người dùng được lưu, truy vấn và ánh xạ vào database như thế nào?
- `user.py`: người dùng là ai, có hành vi nghiệp vụ nào và quyền gì theo vai trò?
- Một ứng dụng Django không bắt buộc phải có cả hai lớp. Đây là quyết định kiến trúc của nhóm, không phải yêu cầu của Django.

Xem thêm: [Thiết kế Accounts và hỏi đáp](accounts-design-and-qa.md), [Luồng đăng ký](accounts-registration-flow.md).
