-- Optional demo data for a fresh handicraft database.
-- Run once after handicraft.sql. Fixed IDs are intentional for testing.
-- Inserts are transactional; duplicate-key or other SQL errors roll them back.
USE handicraft;
SET NAMES utf8mb4;

DROP PROCEDURE IF EXISTS handicraft.seed_handicraft_fixture_v1;

DELIMITER $$

CREATE PROCEDURE handicraft.seed_handicraft_fixture_v1()
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;

    INSERT INTO handicraft.users (id, full_name, email, password_hash, role) VALUES
        (910001, 'Mai Demo', 'mai@handmade.example',
         'pbkdf2_sha256$1500000$sdV0HOj5Hh4M3q9EmoVeYI$lTEOzRNFGsv1BvzsBD6eoBPqGJHREn/65ZXWNc4Sl70=', 'CUSTOMER'),
        (910002, 'An Demo', 'an@handmade.example',
         'pbkdf2_sha256$1500000$jbedNgB8KtArE0HqXKgGaY$z305KLqgAhQu2g74OYxno7C0AmDQuAJW/eC8EIWgSZY=', 'CUSTOMER'),
        (910003, 'Bình Demo', 'binh@handmade.example',
         'pbkdf2_sha256$1500000$O0l184GHsTXXOgj7gbUgYf$7HhSbQuQ/6LcOTlvZX0QoQpHm2+tiT8t8t9QaBXy/Gg=', 'CUSTOMER'),
        (910004, 'Linh Demo', 'linh@handmade.example',
         'pbkdf2_sha256$1500000$z24qG1LvrSMZaAqq0i1HEk$pmFYY0RogPhRl6i1gJ7K55ErPbC91VuXjX54BMx5huM=', 'CUSTOMER'),
        (910005, 'Quản trị Demo', 'admin@handmade.example',
         'pbkdf2_sha256$1500000$kNoCPZoO8An7o9Dr17hpZk$qTbuU3rCKIA50WQNMkIPb5ocpQAV/jZ3L0xBTmf9Cl8=', 'ADMIN');

    INSERT INTO handicraft.categories (id, name, description) VALUES
        (910011, 'Gốm thủ công (demo)', 'Bình, ly và đĩa gốm.'),
        (910012, 'Mây tre đan (demo)', 'Sản phẩm đan thủ công.'),
        (910013, 'Gỗ khắc tên (demo)', 'Quà tặng làm theo yêu cầu.'),
        (910014, 'Tranh thủ công (demo)', 'Danh mục chưa có sản phẩm.');

    INSERT INTO handicraft.products
        (id, category_id, name, description, price,
         fulfillment_type, lead_time_days, is_active)
    VALUES
        (910101, 910011, 'Bình gốm men xanh', 'Hàng có sẵn.',
         150000, 'IN_STOCK', NULL, 1),
        (910102, 910012, 'Túi mây đan', 'Sản phẩm đang hết hàng.',
         220000, 'IN_STOCK', NULL, 1),
        (910103, 910013, 'Móc khóa gỗ khắc tên', 'Khách nhập nội dung cần khắc.',
         80000, 'CUSTOMIZE_FROM_STOCK', 3, 1),
        (910104, 910011, 'Ly gốm men trắng', 'Dùng để thử mua vượt tồn.',
         95000, 'IN_STOCK', NULL, 1),
        (910105, 910011, 'Đĩa gốm men nâu', 'Sản phẩm đã ngừng bán.',
         120000, 'IN_STOCK', NULL, 0),
        (910106, 910013, 'Bảng tên gỗ để bàn', 'Làm theo yêu cầu của khách.',
         180000, 'CUSTOMIZE_FROM_STOCK', 5, 1);

    INSERT INTO handicraft.stock_items (product_id, quantity_available) VALUES
        (910101, 5),
        (910102, 0),
        (910103, 10),
        (910104, 1),
        (910105, 3),
        (910106, 5);

    INSERT INTO handicraft.carts (id, user_id) VALUES
        (910201, 910001),
        (910202, 910002),
        (910203, 910003),
        (910204, 910004);

    INSERT INTO handicraft.cart_items
        (id, cart_id, product_id, quantity, customization_text)
    VALUES
        (910301, 910201, 910101, 2, NULL),
        (910302, 910201, 910103, 1, 'Khắc tên An'),
        (910303, 910203, 910104, 2, NULL),
        (910304, 910204, 910103, 1, NULL);

    INSERT INTO handicraft.orders
        (id, user_id, status, recipient_name, recipient_phone,
         shipping_address, total_amount)
    VALUES
        (910501, 910001, 'PENDING',
         'Người nhận Demo A', '0900000011', 'Địa chỉ mẫu A, TP. Hồ Chí Minh', 230000),
        (910502, 910004, 'CONFIRMED',
         'Người nhận Demo B', '0900000012', 'Địa chỉ mẫu B, TP. Hồ Chí Minh', 180000),
        (910503, 910003, 'SHIPPING',
         'Người nhận Demo C', '0900000013', 'Địa chỉ mẫu C, TP. Hồ Chí Minh', 190000),
        (910504, 910001, 'COMPLETED',
         'Người nhận Demo D', '0900000014', 'Địa chỉ mẫu D, TP. Hồ Chí Minh', 270000),
        (910505, 910001, 'CANCELLED',
         'Người nhận Demo E', '0900000015', 'Địa chỉ mẫu E, TP. Hồ Chí Minh', 150000);

    INSERT INTO handicraft.order_items
        (id, order_id, product_id, product_name, unit_price, quantity,
         fulfillment_type, customization_text, production_status)
    VALUES
        (910601, 910501, 910101, 'Bình gốm men xanh', 150000, 1,
         'IN_STOCK', NULL, NULL),
        (910602, 910501, 910103, 'Móc khóa gỗ khắc tên', 80000, 1,
         'CUSTOMIZE_FROM_STOCK', 'Khắc tên Mai', 'PENDING'),
        (910603, 910502, 910106, 'Bảng tên gỗ để bàn', 180000, 1,
         'CUSTOMIZE_FROM_STOCK', 'Khắc chữ Linh', 'IN_PROGRESS'),
        (910604, 910503, 910104, 'Ly gốm men trắng', 95000, 2,
         'IN_STOCK', NULL, NULL),
        (910605, 910504, 910101, 'Bình gốm men xanh phiên bản cũ', 135000, 2,
         'IN_STOCK', NULL, NULL),
        (910606, 910505, 910101, 'Bình gốm men xanh', 150000, 1,
         'IN_STOCK', NULL, NULL);

    COMMIT;
END$$

DELIMITER ;

CALL handicraft.seed_handicraft_fixture_v1();
DROP PROCEDURE handicraft.seed_handicraft_fixture_v1;


