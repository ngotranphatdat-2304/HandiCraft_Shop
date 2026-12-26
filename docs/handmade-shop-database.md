# Cơ sở dữ liệu Handmade Shop và kịch bản kiểm thử

Database `handicraft` gồm 8 bảng MySQL dùng để quản lý tài khoản, danh mục, sản phẩm, tồn kho, giỏ hàng và đơn hàng. Các cột tiền lưu số nguyên, đơn vị là đồng Việt Nam (VND).

- [handicraft.sql](../database/handicraft.sql) tạo database, các bảng và ràng buộc.
- [AddData.sql](../database/AddData.sql) nạp dữ liệu mẫu để thao tác trên Postman và đối chiếu trong HeidiSQL.

## 1. Cấu trúc và ý nghĩa các bảng

`PK` là khóa chính, `FK` là khóa ngoại. Trừ `stock_items`, mỗi bảng có khóa chính `id` kiểu `BIGINT UNSIGNED` tự tăng. Các cột FK dùng cùng kiểu với khóa được tham chiếu.

| Bảng | Các cột | Vai trò và ràng buộc chính |
| --- | --- | --- |
| `users` | `id` (PK), `full_name`, `email`, `password_hash`, `role` | Lưu tài khoản khách hàng và quản trị viên. Email là duy nhất. `password_hash` chứa mật khẩu đã băm. `role` nhận `CUSTOMER` hoặc `ADMIN`, mặc định là `CUSTOMER`. |
| `categories` | `id` (PK), `name`, `description` | Nhóm sản phẩm theo danh mục. Tên danh mục là duy nhất. Mô tả có thể để trống. |
| `products` | `id` (PK), `category_id` (FK), `name`, `description`, `price`, `fulfillment_type`, `lead_time_days`, `is_active` | Lưu thông tin và giá hiện tại của sản phẩm. Giá phải từ 0 trở lên. `is_active` là `1` khi đang bán và `0` khi ngừng bán, mặc định là `1`. |
| `stock_items` | `product_id` (PK, FK), `quantity_available` | Lưu số lượng tồn kho (thành phẩm `IN_STOCK` hoặc phôi mẫu có sẵn `CUSTOMIZE_FROM_STOCK`). Mỗi sản phẩm có tối đa một dòng tồn kho vì `product_id` cũng là khóa chính. Tồn kho mặc định là 0 và luôn từ 0 trở lên. |
| `carts` | `id` (PK), `user_id` (FK), `updated_at` | Lưu giỏ của người dùng. `user_id` là duy nhất nên mỗi người dùng có tối đa một giỏ. `updated_at` mặc định là thời điểm tạo và backend cập nhật khi giỏ thay đổi. |
| `cart_items` | `id` (PK), `cart_id` (FK), `product_id` (FK), `quantity`, `customization_text` | Mỗi dòng giữ một sản phẩm, số lượng và yêu cầu tùy chỉnh nếu có. Số lượng phải lớn hơn 0. Nội dung tùy chỉnh chấp nhận `NULL` hoặc chuỗi có nội dung sau khi bỏ khoảng trắng ở hai đầu. |
| `orders` | `id` (PK), `user_id` (FK), `status`, `recipient_name`, `recipient_phone`, `shipping_address`, `total_amount`, `created_at` | Lưu người đặt, thông tin giao hàng, trạng thái và tổng tiền. Tổng tiền phải từ 0 trở lên. Trạng thái mặc định là `PENDING` và tập giá trị gồm `PENDING`, `CONFIRMED`, `SHIPPING`, `COMPLETED`, `CANCELLED`. |
| `order_items` | `id` (PK), `order_id` (FK), `product_id` (FK), `product_name`, `unit_price`, `quantity`, `fulfillment_type`, `customization_text`, `production_status` | Lưu từng dòng hàng và bản ghi tên, đơn giá, loại hàng tại thời điểm đặt. Đơn giá phải từ 0 trở lên và số lượng phải lớn hơn 0. Giá hiện tại trong `products` có thể thay đổi trong khi đơn cũ vẫn hiển thị giá đã lưu. |

### Quan hệ và hành vi khi xóa

| Khóa ngoại | Quan hệ | Khi xóa bản ghi được tham chiếu |
| --- | --- | --- |
| `products.category_id → categories.id` | Một danh mục có thể có nhiều sản phẩm. | `RESTRICT` giữ danh mục khi còn sản phẩm tham chiếu. |
| `stock_items.product_id → products.id` | Một sản phẩm có tối đa một dòng tồn kho. | `CASCADE` xóa dòng tồn kho cùng sản phẩm. |
| `carts.user_id → users.id` | Một người dùng có tối đa một giỏ. | `CASCADE` xóa giỏ cùng tài khoản. |
| `cart_items.cart_id → carts.id` | Một giỏ có thể có nhiều dòng hàng. | `CASCADE` xóa các dòng khi xóa giỏ. |
| `cart_items.product_id → products.id` | Một sản phẩm có thể nằm trong nhiều dòng giỏ. | `RESTRICT` giữ sản phẩm khi còn dòng giỏ tham chiếu. |
| `orders.user_id → users.id` | Một người dùng có thể có nhiều đơn. | `RESTRICT` giữ tài khoản khi còn đơn tham chiếu. |
| `order_items.order_id → orders.id` | Một đơn có thể có nhiều dòng hàng. | `CASCADE` xóa các dòng khi xóa đơn. |
| `order_items.product_id → products.id` | Một sản phẩm có thể xuất hiện trong nhiều dòng đơn. | `RESTRICT` giữ sản phẩm khi còn lịch sử đơn tham chiếu. |

### Hàng có sẵn và hàng tùy chỉnh từ mẫu có sẵn

| Thuộc tính | `IN_STOCK` | `CUSTOMIZE_FROM_STOCK` |
| --- | --- | --- |
| `products.lead_time_days` | `NULL` | Số ngày chuẩn bị lớn hơn 0 |
| Dòng `stock_items` trong dữ liệu mẫu | Có một dòng lưu số lượng thành phẩm có thể bán, kể cả khi bằng 0 | Có một dòng lưu số lượng phôi mẫu có sẵn, kể cả khi bằng 0 |
| `order_items.customization_text` | `NULL` | Bắt buộc có nội dung |
| `order_items.production_status` | `NULL` | `PENDING`, `IN_PROGRESS` hoặc `FINISHED` |

MySQL áp dụng các ràng buộc trên từng bảng. Backend kiểm tra giỏ trống, tình trạng mở bán, tồn kho (cho cả `IN_STOCK` và `CUSTOMIZE_FROM_STOCK`), nội dung tùy chỉnh, quyền thao tác và các bước chuyển trạng thái. Khi checkout thành công, backend cần tạo đơn và các dòng hàng, trừ tồn kho và dọn giỏ trong cùng một giao dịch. Khi hủy một đơn `PENDING`, backend cập nhật trạng thái sang `CANCELLED` và hoàn phần tồn đã trừ cho `IN_STOCK` và cho các dòng `CUSTOMIZE_FROM_STOCK` còn ở trạng thái `production_status = PENDING` (không hoàn kho nếu đã `IN_PROGRESS` hoặc `FINISHED`).

### Ràng buộc chuyển trạng thái đơn hàng và sản xuất

- **`orders.status` (một chiều):** `PENDING` → `CONFIRMED` | `CANCELLED`; `CONFIRMED` → `SHIPPING`; `SHIPPING` → `COMPLETED`. Đơn `COMPLETED` và `CANCELLED` không được chuyển tiếp.
- **`order_items.production_status` (ràng buộc hai chiều với `orders.status`):**
  - Chỉ được cập nhật khi `orders.status = CONFIRMED` (bị chặn khi đơn đang `PENDING`, `SHIPPING`, `COMPLETED`, `CANCELLED`).
  - Chỉ tiến một chiều: `PENDING` → `IN_PROGRESS` → `FINISHED`.
  - Khi đơn có sản phẩm `CUSTOMIZE_FROM_STOCK`, **tất cả** các dòng đó phải đạt `FINISHED` mới được chuyển đơn từ `CONFIRMED` → `SHIPPING` (hoàn tất dòng cuối không tự động đổi trạng thái đơn). Đơn chỉ có `IN_STOCK` chuyển thẳng `CONFIRMED` → `SHIPPING`.

## 2. Nạp và tra cứu dữ liệu mẫu

1. Mở kết nối MySQL trong HeidiSQL. Nếu database chưa có các bảng, chạy `handicraft.sql` trước.
2. Mở và chạy toàn bộ `AddData.sql` một lần trên database kiểm thử. Script dùng ID cố định và sẽ hoàn tác toàn bộ phần chèn nếu gặp lỗi như trùng ID, email hoặc tên danh mục.
3. Sau khi nạp, có 5 tài khoản, 4 danh mục, 6 sản phẩm, 6 dòng tồn kho, 4 giỏ với tổng 4 dòng hàng, và 5 đơn với tổng 6 dòng hàng. Các số đếm này chỉ tính dữ liệu mẫu.

Các tài khoản demo dùng mật khẩu `HandicraftDemo!2026`. Đăng nhập bằng bộ tài khoản này cần backend kiểm tra hash PBKDF2 từ `users.password_hash`.

| Tài khoản | ID người dùng | Vai trò | Giỏ ban đầu |
| --- | --- | --- | --- |
| `mai@handmade.example` | `910001` | `CUSTOMER` | `910201` có 2 bình gốm và 1 móc khóa với yêu cầu `Khắc tên An`. |
| `an@handmade.example` | `910002` | `CUSTOMER` | `910202` trống. |
| `binh@handmade.example` | `910003` | `CUSTOMER` | `910203` có 2 ly gốm, trong khi kho còn 1. |
| `linh@handmade.example` | `910004` | `CUSTOMER` | `910204` có 1 móc khóa chưa nhập yêu cầu khắc. |
| `admin@handmade.example` | `910005` | `ADMIN` | Chưa có giỏ mẫu. |

| ID sản phẩm | Sản phẩm | Giá (VND) | Dữ liệu ban đầu |
| --- | --- | ---: | --- |
| `910101` | Bình gốm men xanh | 150.000 | Có sẵn, tồn 5, đang bán. |
| `910102` | Túi mây đan | 220.000 | Có sẵn, tồn 0, đang bán. |
| `910103` | Móc khóa gỗ khắc tên | 80.000 | Tùy chỉnh từ mẫu có sẵn (`CUSTOMIZE_FROM_STOCK`), tồn phôi 10, 3 ngày. |
| `910104` | Ly gốm men trắng | 95.000 | Có sẵn, tồn 1, đang bán. |
| `910105` | Đĩa gốm men nâu | 120.000 | Có sẵn, tồn 3, đã ngừng bán. |
| `910106` | Bảng tên gỗ để bàn | 180.000 | Tùy chỉnh từ mẫu có sẵn (`CUSTOMIZE_FROM_STOCK`), tồn phôi 5, 5 ngày. |

Danh mục `910014` (Tranh thủ công) đang trống. Các đơn có sẵn `910501` đến `910505` lần lượt ở trạng thái `PENDING`, `CONFIRMED`, `SHIPPING`, `COMPLETED` và `CANCELLED`. Số tồn mẫu đã tính đến lịch sử này.

## 3. Kịch bản kiểm thử bằng Postman

Gọi API theo các route đã triển khai. Với các ca checkout, điền tên người nhận, số điện thoại và địa chỉ hợp lệ. Bảng dưới ghi kết quả mong đợi để đối chiếu với phản hồi API và dữ liệu MySQL.

| Ca | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **1. Checkout thành công** | Đăng nhập Mai, xem giỏ `910201` rồi checkout. Ghi lại ID đơn mới từ phản hồi. | Đơn `PENDING`, tổng **380.000 đ** (2 × 150.000 + 80.000). Tồn bình gốm `910101` từ **5 xuống 3**, tồn phôi móc khóa `910103` từ **10 xuống 9**. Dòng móc khóa có yêu cầu `Khắc tên An` và trạng thái sản xuất `PENDING`. Giỏ Mai trống. |
| **2. Giỏ trống** | Đăng nhập An và thử checkout giỏ `910202`. | API báo giỏ trống. Số đơn và tồn kho giữ nguyên. |
| **3. Hết hàng và ngừng bán** | Dùng tài khoản An, lần lượt thử thêm túi mây `910102` và đĩa gốm `910105`. | Túi mây bị từ chối vì tồn bằng 0. Đĩa gốm bị từ chối vì `is_active = 0`. Giỏ An vẫn trống. |
| **4. Checkout vượt tồn kho** | Đăng nhập Bình, checkout giỏ `910203` đang có 2 ly gốm `910104`. | Checkout bị từ chối. Tồn ly gốm vẫn là 1, giỏ vẫn có 2 ly và số đơn của Bình giữ nguyên. |
| **5. Hàng tùy chỉnh thiếu nội dung** | Đăng nhập Linh, thử checkout giỏ `910204`. Sau đó sửa dòng `910304` thành `Khắc tên Linh` và thử lại. | Lần đầu báo thiếu nội dung khắc. Lần sau tạo đơn **80.000 đ**, trừ tồn phôi `910103` đi 1, lưu nội dung khắc và đặt `production_status = PENDING`. |
| **6. Kiểm tra giá lịch sử** | Dùng tài khoản Mai xem đơn `910504`, rồi xem sản phẩm `910101`. | Đơn cũ giữ tên `Bình gốm men xanh phiên bản cũ` và đơn giá **135.000 đ**, tổng **270.000 đ** cho 2 bình. Giá hiện tại của sản phẩm là **150.000 đ**. |
| **7. Hủy đơn và hoàn kho** | Dùng tài khoản Mai hủy đơn mới từ ca 1 khi đơn còn `PENDING`, rồi gửi lại yêu cầu hủy. | Lần đầu đơn chuyển sang `CANCELLED`, tồn bình gốm `910101` tăng từ **3 lên 5**, và tồn phôi móc khóa `910103` tăng từ **9 lên 10** (vì dòng `910103` còn `production_status = PENDING`; nếu đã `IN_PROGRESS` hoặc `FINISHED` thì không hoàn tồn phôi). Lần gọi lại bị từ chối và giữ nguyên tồn kho. |
| **8. Theo dõi sản xuất** | Dùng tài khoản quản trị xem đơn `910502` và dòng hàng `910603`. Nếu có API cập nhật sản xuất, chuyển dòng sang `FINISHED`. | Ban đầu đơn là `CONFIRMED` và dòng hàng là `IN_PROGRESS`. Sau thao tác, dòng hàng có `production_status = FINISHED`. |

Để demo ngắn, chạy **ca 1 → ca 4 → ca 7**. Thứ tự này cho thấy luồng thành công, luồng bị từ chối do vượt tồn và việc hoàn kho một lần khi hủy.

## 4. Query đối chiếu trong HeidiSQL

Chạy trước và sau khi gọi API để so sánh tồn kho, giỏ hàng và chi tiết đơn.

```sql
USE handicraft;

SELECT p.id, p.name, p.fulfillment_type, p.is_active, s.quantity_available
FROM products AS p
LEFT JOIN stock_items AS s ON s.product_id = p.id
WHERE p.id BETWEEN 910101 AND 910106
ORDER BY p.id;

SELECT u.email, c.id AS cart_id, i.id AS cart_item_id,
       i.product_id, i.quantity, i.customization_text
FROM users AS u
JOIN carts AS c ON c.user_id = u.id
LEFT JOIN cart_items AS i ON i.cart_id = c.id
WHERE u.id BETWEEN 910001 AND 910004
ORDER BY c.id, i.id;

SELECT o.id, o.user_id, o.status, o.total_amount,
       SUM(i.unit_price * i.quantity) AS items_total,
       o.total_amount = SUM(i.unit_price * i.quantity) AS totals_match
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.id
WHERE o.user_id BETWEEN 910001 AND 910004
GROUP BY o.id, o.user_id, o.status, o.total_amount
ORDER BY o.id DESC;

SELECT o.id AS order_id, i.id AS item_id, i.product_id, i.product_name,
       i.unit_price, p.price AS current_price, i.quantity,
       i.customization_text, i.production_status
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.id
JOIN products AS p ON p.id = i.product_id
WHERE o.user_id BETWEEN 910001 AND 910004
ORDER BY o.id DESC, i.id;
```

Sau khi nạp, `totals_match` là `1` cho cả 5 đơn mẫu. Sau ca 1, đối chiếu đơn mới theo ID trả về và kiểm tra tồn của `910101`. Sau ca 7, dùng lại ID đó để kiểm tra trạng thái đơn và số tồn đã hoàn.
