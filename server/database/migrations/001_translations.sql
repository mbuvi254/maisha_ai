CREATE TABLE IF NOT EXISTS translations (
    id CHAR(36) PRIMARY KEY,
    user_id CHAR(36) NOT NULL,
    source_text TEXT NOT NULL,
    translated_text TEXT NOT NULL,
    source_language VARCHAR(10) NOT NULL DEFAULT 'en',
    target_language VARCHAR(10) NOT NULL DEFAULT 'sw',
    provider VARCHAR(30) NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    INDEX idx_translations_user_created (user_id, created_at, id)
) CHARACTER SET utf8mb4;
