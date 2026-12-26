-- MySQL 8.0/8.4 | Monetary values are whole Vietnamese dong (VND).
-- Fresh installation: run once to create the handicraft schema and its 8 tables.
-- Existing databases are not renamed or dropped. No data is copied from them.
CREATE DATABASE IF NOT EXISTS handicraft
    CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_as_ci;
USE handicraft;
SET NAMES utf8mb4;

CREATE TABLE handicraft.users (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(255) NOT NULL CHECK (CHAR_LENGTH(TRIM(full_name)) > 0),
    email VARCHAR(254) COLLATE utf8mb4_0900_as_ci NOT NULL UNIQUE
        CHECK (CHAR_LENGTH(email) > 0 AND CHAR_LENGTH(email) = CHAR_LENGTH(TRIM(email))),
    password_hash VARCHAR(255) NOT NULL CHECK (CHAR_LENGTH(password_hash) > 0),
    role VARCHAR(8) COLLATE utf8mb4_0900_bin NOT NULL DEFAULT 'CUSTOMER'
        CHECK (role IN ('CUSTOMER', 'ADMIN'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_as_ci;

CREATE TABLE handicraft.categories (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) NOT NULL UNIQUE CHECK (CHAR_LENGTH(TRIM(name)) > 0),
    description TEXT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_as_ci;

CREATE TABLE handicraft.products (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    category_id BIGINT UNSIGNED NOT NULL,
    name VARCHAR(255) NOT NULL CHECK (CHAR_LENGTH(TRIM(name)) > 0),
    description TEXT,
    price BIGINT NOT NULL CHECK (price >= 0),
    fulfillment_type VARCHAR(20) COLLATE utf8mb4_0900_bin NOT NULL
        CHECK (fulfillment_type IN ('IN_STOCK', 'CUSTOMIZE_FROM_STOCK')),
    lead_time_days INT,
    is_active TINYINT NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    CHECK (
        (fulfillment_type = 'IN_STOCK' AND lead_time_days IS NULL)
        OR (fulfillment_type = 'CUSTOMIZE_FROM_STOCK' AND lead_time_days IS NOT NULL AND lead_time_days > 0)
    ),
    INDEX idx_products_category (category_id),
    CONSTRAINT fk_products_category FOREIGN KEY (category_id) REFERENCES handicraft.categories(id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_as_ci;

CREATE TABLE handicraft.stock_items (
    product_id BIGINT UNSIGNED NOT NULL PRIMARY KEY,
    quantity_available BIGINT NOT NULL DEFAULT 0 CHECK (quantity_available >= 0),
    CONSTRAINT fk_stock_items_product FOREIGN KEY (product_id) REFERENCES handicraft.products(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_as_ci;

CREATE TABLE handicraft.carts (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT UNSIGNED NOT NULL UNIQUE,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_carts_user FOREIGN KEY (user_id) REFERENCES handicraft.users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_as_ci;

CREATE TABLE handicraft.cart_items (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    cart_id BIGINT UNSIGNED NOT NULL,
    product_id BIGINT UNSIGNED NOT NULL,
    quantity BIGINT NOT NULL CHECK (quantity > 0),
    customization_text TEXT CHECK (customization_text IS NULL OR CHAR_LENGTH(TRIM(customization_text)) > 0),
    INDEX idx_cart_items_cart (cart_id),
    INDEX idx_cart_items_product (product_id),
    CONSTRAINT fk_cart_items_cart FOREIGN KEY (cart_id) REFERENCES handicraft.carts(id) ON DELETE CASCADE,
    CONSTRAINT fk_cart_items_product FOREIGN KEY (product_id) REFERENCES handicraft.products(id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_as_ci;

CREATE TABLE handicraft.orders (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT UNSIGNED NOT NULL,
    status VARCHAR(12) COLLATE utf8mb4_0900_bin NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING', 'CONFIRMED', 'SHIPPING', 'COMPLETED', 'CANCELLED')),
    recipient_name VARCHAR(255) NOT NULL CHECK (CHAR_LENGTH(TRIM(recipient_name)) > 0),
    recipient_phone VARCHAR(32) NOT NULL CHECK (CHAR_LENGTH(TRIM(recipient_phone)) > 0),
    shipping_address TEXT NOT NULL CHECK (CHAR_LENGTH(TRIM(shipping_address)) > 0),
    total_amount BIGINT NOT NULL CHECK (total_amount >= 0),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_orders_user_created (user_id, created_at),
    CONSTRAINT fk_orders_user FOREIGN KEY (user_id) REFERENCES handicraft.users(id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_as_ci;

CREATE TABLE handicraft.order_items (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    order_id BIGINT UNSIGNED NOT NULL,
    product_id BIGINT UNSIGNED NOT NULL,
    product_name VARCHAR(255) NOT NULL CHECK (CHAR_LENGTH(TRIM(product_name)) > 0),
    unit_price BIGINT NOT NULL CHECK (unit_price >= 0),
    quantity BIGINT NOT NULL CHECK (quantity > 0),
    fulfillment_type VARCHAR(20) COLLATE utf8mb4_0900_bin NOT NULL
        CHECK (fulfillment_type IN ('IN_STOCK', 'CUSTOMIZE_FROM_STOCK')),
    customization_text TEXT,
    production_status VARCHAR(11) COLLATE utf8mb4_0900_bin,
    CHECK (
        (fulfillment_type = 'IN_STOCK' AND customization_text IS NULL AND production_status IS NULL)
        OR (
            fulfillment_type = 'CUSTOMIZE_FROM_STOCK'
            AND customization_text IS NOT NULL AND CHAR_LENGTH(TRIM(customization_text)) > 0
            AND production_status IS NOT NULL
            AND production_status IN ('PENDING', 'IN_PROGRESS', 'FINISHED')
        )
    ),
    INDEX idx_order_items_order (order_id),
    INDEX idx_order_items_product (product_id),
    CONSTRAINT fk_order_items_order FOREIGN KEY (order_id) REFERENCES handicraft.orders(id) ON DELETE CASCADE,
    CONSTRAINT fk_order_items_product FOREIGN KEY (product_id) REFERENCES handicraft.products(id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_as_ci;

-- Python sets carts.updated_at when a cart changes and coordinates checkout
-- and cancellation in transactions, including stock and order status updates.
