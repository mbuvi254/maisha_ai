"""Anonymous browser sessions and ownership checks for saved chats."""
import uuid

from flask import abort, session

from app.models.chat_model import ChatModel


def initialize_session():
    session.permanent = True
    if not session.get("user_id"):
        session["user_id"] = str(uuid.uuid4())


def require_chat_owner(chat_id):
    chat = ChatModel().get_chat_by_id(chat_id)
    if chat is None or chat[1] != session.get("user_id"):
        abort(404)
    return chat
