from app.config.database import Database
import uuid

class ChatModel:
    def __init__(self):
        self.db = Database()
        self.connection = self.db.get_connection()

    # CREATE
    def create_chat(self, user_id, title="New Chat", workspace_id=None, model_id=None):
        chat_id = str(uuid.uuid4())
        with self.connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO chats (id, user_id, title, workspace_id, model_id)
                VALUES (%s, %s, %s, %s, %s)
            """, (chat_id, user_id, title, workspace_id, model_id))
            self.connection.commit()
            return chat_id

    # READ
    def get_chats(self):
        with self.connection.cursor() as cursor:
            cursor.execute("SELECT * FROM chats WHERE deleted_at IS NULL")
            return cursor.fetchall()

    def get_chat_by_id(self, chat_id):
        with self.connection.cursor() as cursor:
            cursor.execute("""
                SELECT * FROM chats WHERE id = %s AND deleted_at IS NULL
            """, (chat_id,))
            return cursor.fetchone()

    def get_user_chats(self, user_id, include_archived=False):
        if include_archived:
            with self.connection.cursor() as cursor:
                cursor.execute("""
                    SELECT * FROM chats WHERE user_id = %s AND deleted_at IS NULL
                    ORDER BY is_pinned DESC, updated_at DESC
                """, (user_id,))
        else:
            with self.connection.cursor() as cursor:
                cursor.execute("""
                    SELECT * FROM chats WHERE user_id = %s AND deleted_at IS NULL AND is_archived = FALSE
                    ORDER BY is_pinned DESC, updated_at DESC
                """, (user_id,))
        return cursor.fetchall()

    def get_archived_chats(self, user_id):
        with self.connection.cursor() as cursor:
            cursor.execute("""
                SELECT * FROM chats WHERE user_id = %s AND is_archived = TRUE AND deleted_at IS NULL
                ORDER BY updated_at DESC
            """, (user_id,))
        return cursor.fetchall()

    # UPDATE
    def update_chat(self, chat_id, title=None, is_pinned=None, is_archived=None, model_id=None):
        updates = []
        params = []
        
        if title is not None:
            updates.append("title = %s")
            params.append(title)
        if is_pinned is not None:
            updates.append("is_pinned = %s")
            params.append(is_pinned)
        if is_archived is not None:
            updates.append("is_archived = %s")
            params.append(is_archived)
        if model_id is not None:
            updates.append("model_id = %s")
            params.append(model_id)
        
        if not updates:
            return False
        
        params.append(chat_id)
        
        with self.connection.cursor() as cursor:
            cursor.execute(f"""
                UPDATE chats SET {', '.join(updates)}
                WHERE id = %s AND deleted_at IS NULL
            """, params)
            self.connection.commit()
            return cursor.rowcount > 0

    def pin_chat(self, chat_id):
        return self.update_chat(chat_id, is_pinned=True)

    def unpin_chat(self, chat_id):
        return self.update_chat(chat_id, is_pinned=False)

    def archive_chat(self, chat_id):
        return self.update_chat(chat_id, is_archived=True)

    def unarchive_chat(self, chat_id):
        return self.update_chat(chat_id, is_archived=False)

    # DELETE
    def delete_chat(self, chat_id):
        with self.connection.cursor() as cursor:
            cursor.execute("""
                UPDATE chats SET deleted_at = CURRENT_TIMESTAMP
                WHERE id = %s AND deleted_at IS NULL
            """, (chat_id,))
            self.connection.commit()
            return cursor.rowcount > 0

    def restore_chat(self, chat_id):
        with self.connection.cursor() as cursor:
            cursor.execute("""
                UPDATE chats SET deleted_at = NULL
                WHERE id = %s AND deleted_at IS NOT NULL
            """, (chat_id,))
            self.connection.commit()
            return cursor.rowcount > 0

    def hard_delete_chat(self, chat_id):
        with self.connection.cursor() as cursor:
            cursor.execute("DELETE FROM chats WHERE id = %s", (chat_id,))
            self.connection.commit()
            return cursor.rowcount > 0
