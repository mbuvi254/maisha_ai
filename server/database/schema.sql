CREATE TABLE IF NOT EXISTS chats (
                id CHAR(36) PRIMARY KEY,
                user_id CHAR(36) NOT NULL,
                workspace_id CHAR(36) DEFAULT NULL,
                model_id CHAR(36) DEFAULT NULL,

                title VARCHAR(255) DEFAULT 'New Chat',

                is_pinned BOOLEAN DEFAULT FALSE,
                is_archived BOOLEAN DEFAULT FALSE,

                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                    ON UPDATE CURRENT_TIMESTAMP,
                deleted_at DATETIME DEFAULT NULL,

                INDEX idx_chats_user (user_id, deleted_at, updated_at)
            );
CREATE TABLE IF NOT EXISTS messages (
                id CHAR(36) PRIMARY KEY,
                chat_id CHAR(36) NOT NULL,
                role ENUM('user', 'assistant', 'system') NOT NULL,
                content TEXT NOT NULL,
                reasoning TEXT DEFAULT NULL,
                reasoning_details JSON DEFAULT NULL,

                created_at DATETIME(6) DEFAULT CURRENT_TIMESTAMP(6),

                FOREIGN KEY (chat_id) REFERENCES chats(id) ON DELETE CASCADE,
                INDEX idx_messages_chat (chat_id, created_at)
            );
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
