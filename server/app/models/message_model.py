from app.config.database import Database
import uuid
import json

class MessageModel:
    def __init__(self):
        self.db = Database()
        self.connection = self.db.get_connection()

    # CREATE
    def create_message(self, chat_id, role, content, reasoning=None, reasoning_details=None):
        message_id = str(uuid.uuid4())
        reasoning_details_json = json.dumps(reasoning_details) if reasoning_details else None
        
        with self.connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO messages (id, chat_id, role, content, reasoning, reasoning_details)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (message_id, chat_id, role, content, reasoning, reasoning_details_json))
            self.connection.commit()
            return message_id

    # READ
    def get_messages(self, chat_id):
        with self.connection.cursor() as cursor:
            cursor.execute("""
                SELECT * FROM messages WHERE chat_id = %s ORDER BY created_at ASC, FIELD(role, 'system', 'user', 'assistant'), id ASC
            """, (chat_id,))
            return cursor.fetchall()

    def get_message_by_id(self, message_id):
        with self.connection.cursor() as cursor:
            cursor.execute("SELECT * FROM messages WHERE id = %s", (message_id,))
            return cursor.fetchone()

    def get_chat_messages_for_api(self, chat_id):
        """Get messages formatted for API call (includes reasoning_details)"""
        with self.connection.cursor() as cursor:
            cursor.execute("""
                SELECT role, content, reasoning_details
                FROM messages WHERE chat_id = %s ORDER BY created_at ASC, FIELD(role, 'system', 'user', 'assistant'), id ASC
            """, (chat_id,))
            messages = cursor.fetchall()
            result = []
            for msg in messages:
                message_dict = {
                    'role': msg[0],
                    'content': msg[1]
                }
                if msg[2]:
                    message_dict['reasoning_details'] = json.loads(msg[2])
                result.append(message_dict)
            return result

    # UPDATE
    def update_message(self, message_id, content=None, reasoning=None, reasoning_details=None):
        updates = []
        params = []
        
        if content is not None:
            updates.append("content = %s")
            params.append(content)
        if reasoning is not None:
            updates.append("reasoning = %s")
            params.append(reasoning)
        if reasoning_details is not None:
            updates.append("reasoning_details = %s")
            params.append(json.dumps(reasoning_details))
        
        if not updates:
            return False
        
        params.append(message_id)
        
        with self.connection.cursor() as cursor:
            cursor.execute(f"""
                UPDATE messages SET {', '.join(updates)}
                WHERE id = %s
            """, params)
            self.connection.commit()
            return cursor.rowcount > 0

    # DELETE
    def delete_message(self, message_id):
        with self.connection.cursor() as cursor:
            cursor.execute("DELETE FROM messages WHERE id = %s", (message_id,))
            self.connection.commit()
            return cursor.rowcount > 0

    def delete_chat_messages(self, chat_id):
        with self.connection.cursor() as cursor:
            cursor.execute("DELETE FROM messages WHERE chat_id = %s", (chat_id,))
            self.connection.commit()
            return cursor.rowcount
