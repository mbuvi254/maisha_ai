import json
import uuid

from app.models.chat_model import ChatModel
from app.models.message_model import MessageModel

class ChatService:
    def __init__(self):
        self.chat_model = ChatModel()
        self.message_model = MessageModel()
    
    def create_chat(self, user_id, title="New Chat", workspace_id=None, model_id=None):
        return self.chat_model.create_chat(user_id, title, workspace_id, model_id)
    
    def get_chats(self):
        return self.chat_model.get_chats()
    
    def get_chat_by_id(self, chat_id):
        return self.chat_model.get_chat_by_id(chat_id)
    
    def get_user_chats(self, user_id, include_archived=False):
        return self.chat_model.get_user_chats(user_id, include_archived)
    
    def get_archived_chats(self, user_id):
        return self.chat_model.get_archived_chats(user_id)
    
    def update_chat(self, chat_id, title=None, is_pinned=None, is_archived=None, model_id=None):
        return self.chat_model.update_chat(chat_id, title, is_pinned, is_archived, model_id)
    
    def pin_chat(self, chat_id):
        return self.chat_model.pin_chat(chat_id)
    
    def unpin_chat(self, chat_id):
        return self.chat_model.unpin_chat(chat_id)
    
    def archive_chat(self, chat_id):
        return self.chat_model.archive_chat(chat_id)
    
    def unarchive_chat(self, chat_id):
        return self.chat_model.unarchive_chat(chat_id)
    
    def delete_chat(self, chat_id):
        return self.chat_model.delete_chat(chat_id)
    
    def restore_chat(self, chat_id):
        return self.chat_model.restore_chat(chat_id)
    
    def hard_delete_chat(self, chat_id):
        return self.chat_model.hard_delete_chat(chat_id)
    
    # Message operations
    def add_message(self, chat_id, role, content, reasoning=None, reasoning_details=None):
        return self.message_model.create_message(chat_id, role, content, reasoning, reasoning_details)
    
    def get_chat_messages(self, chat_id):
        return self.message_model.get_messages(chat_id)
    
    def get_chat_messages_for_api(self, chat_id):
        return self.message_model.get_chat_messages_for_api(chat_id)
    
    # Save session chat to database
    def save_chat_from_session(self, session_messages, user_id, title=None):
        if not session_messages:
            return None
        
        # Create new chat
        chat_id = self.create_chat(user_id, title or "New Chat")
        
        # Save all messages
        for msg in session_messages:
            self.add_message(
                chat_id=chat_id,
                role=msg['role'],
                content=msg['content'],
                reasoning=msg.get('reasoning'),
                reasoning_details=msg.get('reasoning_details')
            )
        
        return chat_id
    
    # Load chat from database to session format
    def load_chat_to_session(self, chat_id):
        chat = self.get_chat_by_id(chat_id)
        if not chat:
            return None
        
        messages = self.get_chat_messages(chat_id)
        
        # Convert to session format
        session_messages = []
        for msg in messages:
            session_msg = {
                'role': msg[2],  # role
                'content': msg[3]  # content
            }
            if msg[4]:  # reasoning
                session_msg['reasoning'] = msg[4]
            if msg[5]:
                import json
                session_msg['reasoning_details'] = json.loads(msg[5])
            session_messages.append(session_msg)
        
        return {
            'chat_id': chat_id,
            'title': chat[4],  # title
            'messages': session_messages
        }

    def save_turn(self, chat_id, user_id, content, answer, expected_count):
        """Commit a complete turn atomically; reject concurrent edits/deletion."""
        connection = self.chat_model.connection
        try:
            # End the read snapshot used to assemble provider history.
            connection.rollback()
            connection.begin()
            with connection.cursor() as cursor:
                if chat_id:
                    cursor.execute("SELECT user_id, deleted_at FROM chats WHERE id = %s FOR UPDATE", (chat_id,))
                    row = cursor.fetchone()
                    if not row or row[0] != user_id or row[1] is not None:
                        connection.rollback()
                        return None
                    cursor.execute("SELECT COUNT(*) FROM messages WHERE chat_id = %s", (chat_id,))
                    if cursor.fetchone()[0] != expected_count:
                        connection.rollback()
                        return None
                else:
                    chat_id = str(uuid.uuid4())
                    title = " ".join(content.split())[:80]
                    cursor.execute("INSERT INTO chats (id, user_id, title) VALUES (%s, %s, %s)",
                                   (chat_id, user_id, title))
                for role, text, reasoning, details in (
                    ("user", content, None, None),
                    ("assistant", answer["content"], answer.get("reasoning"), answer.get("reasoning_details")),
                ):
                    cursor.execute("""INSERT INTO messages
                        (id, chat_id, role, content, reasoning, reasoning_details, created_at)
                        VALUES (%s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP(6))""",
                        (str(uuid.uuid4()), chat_id, role, text, reasoning,
                         json.dumps(details) if details is not None else None))
                cursor.execute("UPDATE chats SET updated_at = CURRENT_TIMESTAMP WHERE id = %s", (chat_id,))
            connection.commit()
            return chat_id
        except Exception:
            connection.rollback()
            raise
