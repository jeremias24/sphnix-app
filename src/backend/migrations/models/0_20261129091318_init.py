from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        CREATE TABLE IF NOT EXISTS `categories` (
    `id` INT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    `name` VARCHAR(60) NOT NULL,
    `is_active` BOOL NOT NULL,
    `sort_order` INT NOT NULL
) CHARACTER SET utf8mb4;
CREATE TABLE IF NOT EXISTS `items` (
    `id` INT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    `name` VARCHAR(150) NOT NULL,
    `price` DECIMAL(10,2) NOT NULL,
    `is_active` BOOL NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL
) CHARACTER SET utf8mb4 COMMENT='Something on the menu. An item may sit in several categories.';
CREATE TABLE IF NOT EXISTS `users` (
    `id` INT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    `username` VARCHAR(50) NOT NULL UNIQUE,
    `email` VARCHAR(150) UNIQUE,
    `password_hash` VARCHAR(255) NOT NULL,
    `password_changed_at` DATETIME(6),
    `employee_no` VARCHAR(30),
    `first_name` VARCHAR(60),
    `last_name` VARCHAR(60),
    `section` VARCHAR(100),
    `department` VARCHAR(100),
    `division` VARCHAR(100),
    `position` VARCHAR(100),
    `is_active` BOOL NOT NULL,
    `last_login_at` DATETIME(6),
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL
) CHARACTER SET utf8mb4 COMMENT='A person who can sign in to the app. `id` is the employeeId the app shows.';
CREATE TABLE IF NOT EXISTS `orders` (
    `id` INT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    `status` VARCHAR(10) NOT NULL COMMENT 'OPEN: open\nCLOSED: closed',
    `note` VARCHAR(200),
    `total` DECIMAL(10,2) NOT NULL,
    `client_ref` VARCHAR(40) NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    `user_id` INT NOT NULL,
    UNIQUE KEY `uid_orders_user_id_64b6fe` (`user_id`, `client_ref`),
    CONSTRAINT `fk_orders_users_411bb784` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT,
    KEY `idx_orders_user_id_705a43` (`user_id`, `created_at`),
    KEY `idx_orders_status_c63842` (`status`, `created_at`)
) CHARACTER SET utf8mb4 COMMENT='An advance order. Pending items reserve the user\\'s balance until decided.';
CREATE TABLE IF NOT EXISTS `order_items` (
    `id` INT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    `name` VARCHAR(150) NOT NULL,
    `price` DECIMAL(10,2) NOT NULL,
    `quantity` INT NOT NULL,
    `total` DECIMAL(10,2) NOT NULL,
    `status` VARCHAR(10) NOT NULL COMMENT 'PENDING: pending\nACCEPTED: accepted\nREJECTED: rejected\nCANCELLED: cancelled',
    `reason` VARCHAR(150),
    `decided_at` DATETIME(6),
    `item_id` INT NOT NULL,
    `order_id` INT NOT NULL,
    CONSTRAINT `fk_order_it_items_62a29173` FOREIGN KEY (`item_id`) REFERENCES `items` (`id`) ON DELETE RESTRICT,
    CONSTRAINT `fk_order_it_orders_b892ad0e` FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`) ON DELETE CASCADE,
    KEY `idx_order_items_status_54a528` (`status`)
) CHARACTER SET utf8mb4;
CREATE TABLE IF NOT EXISTS `ledger_entries` (
    `id` INT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    `source` VARCHAR(20) NOT NULL COMMENT 'ALLOWANCE: allowance\nCREDIT: credit\nPURCHASE: purchase',
    `label` VARCHAR(150) NOT NULL,
    `quantity` INT NOT NULL,
    `price` DECIMAL(10,2) NOT NULL,
    `credit` DECIMAL(10,2) NOT NULL,
    `debit` DECIMAL(10,2) NOT NULL,
    `occurred_at` DATETIME(6) NOT NULL,
    `created_by` VARCHAR(50),
    `order_item_id` INT,
    `user_id` INT NOT NULL,
    CONSTRAINT `fk_ledger_e_order_it_0a38cb75` FOREIGN KEY (`order_item_id`) REFERENCES `order_items` (`id`) ON DELETE SET NULL,
    CONSTRAINT `fk_ledger_e_users_eee16a58` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT,
    KEY `idx_ledger_entr_occurre_54d3be` (`occurred_at`),
    KEY `idx_ledger_entr_user_id_a15ca6` (`user_id`, `occurred_at`)
) CHARACTER SET utf8mb4 COMMENT='Every peso in or out of a user\\'s balance. balance = SUM(credit - debit).';
CREATE TABLE IF NOT EXISTS `aerich` (
    `id` INT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    `version` VARCHAR(255) NOT NULL,
    `app` VARCHAR(100) NOT NULL,
    `content` JSON NOT NULL
) CHARACTER SET utf8mb4;
CREATE TABLE IF NOT EXISTS `item_categories` (
    `items_id` INT NOT NULL,
    `category_id` INT NOT NULL,
    FOREIGN KEY (`items_id`) REFERENCES `items` (`id`) ON DELETE CASCADE,
    FOREIGN KEY (`category_id`) REFERENCES `categories` (`id`) ON DELETE CASCADE,
    UNIQUE KEY `uidx_item_catego_items_i_af3db0` (`items_id`, `category_id`)
) CHARACTER SET utf8mb4;"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        """


MODELS_STATE = (
    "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"
)
