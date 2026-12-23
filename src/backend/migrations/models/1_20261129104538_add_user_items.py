from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        CREATE TABLE IF NOT EXISTS `user_items` (
    `id` INT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    `title` VARCHAR(150) NOT NULL,
    `description` LONGTEXT,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    `user_id` INT NOT NULL,
    CONSTRAINT `fk_user_ite_users_c65eeacd` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) CHARACTER SET utf8mb4 COMMENT='A record the user keeps in the app (the simple CRUD in the mobile app). Each user sees only';"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        DROP TABLE IF EXISTS `user_items`;"""


MODELS_STATE = (
    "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"
)
