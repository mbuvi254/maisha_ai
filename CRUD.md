# Database CRUD Operations

This document describes the CRUD operations available for the Chat and Message models.

## Database Schema

### Chats Table
- `id` (CHAR(36) PRIMARY KEY) - UUID
- `user_id` (CHAR(36) NOT NULL) - User UUID
- `workspace_id` (CHAR(36) DEFAULT NULL) - Workspace UUID
- `model_id` (CHAR(36) DEFAULT NULL) - Model UUID
- `title` (VARCHAR(255) DEFAULT 'New Chat')
- `is_pinned` (BOOLEAN DEFAULT FALSE)
- `is_archived` (BOOLEAN DEFAULT FALSE)
- `created_at` (DATETIME DEFAULT CURRENT_TIMESTAMP)
- `updated_at` (DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP)
- `deleted_at` (DATETIME DEFAULT NULL)

### Messages Table
- `id` (CHAR(36) PRIMARY KEY) - UUID
- `chat_id` (CHAR(36) NOT NULL) - Chat UUID (Foreign Key)
- `role` (ENUM('user', 'assistant', 'system') NOT NULL)
- `content` (TEXT NOT NULL)
- `reasoning` (TEXT DEFAULT NULL)
- `reasoning_details` (JSON DEFAULT NULL)
- `created_at` (DATETIME DEFAULT CURRENT_TIMESTAMP)

## ChatModel CRUD Operations

### CREATE
```python
from app.models import ChatModel

chat_model = ChatModel()
chat_id = chat_model.create_chat(
    user_id="user-uuid",
    title="My Chat",
    workspace_id="workspace-uuid",  # optional
    model_id="model-uuid"  # optional
)
```

### READ
```python
# Get all chats (non-deleted)
chats = chat_model.get_chats()

# Get chat by ID
chat = chat_model.get_chat_by_id(chat_id)

# Get user's chats (excluding archived)
user_chats = chat_model.get_user_chats(user_id)

# Get user's chats (including archived)
user_chats = chat_model.get_user_chats(user_id, include_archived=True)

# Get archived chats for user
archived = chat_model.get_archived_chats(user_id)
```

### UPDATE
```python
# Update chat fields
chat_model.update_chat(
    chat_id,
    title="New Title",
    is_pinned=True,
    is_archived=False,
    model_id="new-model-id"
)

# Convenience methods
chat_model.pin_chat(chat_id)
chat_model.unpin_chat(chat_id)
chat_model.archive_chat(chat_id)
chat_model.unarchive_chat(chat_id)
```

### DELETE
```python
# Soft delete (sets deleted_at)
chat_model.delete_chat(chat_id)

# Restore soft-deleted chat
chat_model.restore_chat(chat_id)

# Hard delete (permanent)
chat_model.hard_delete_chat(chat_id)
```

## MessageModel CRUD Operations

### CREATE
```python
from app.models import MessageModel

message_model = MessageModel()
message_id = message_model.create_message(
    chat_id="chat-uuid",
    role="user",  # or "assistant", "system"
    content="Message content",
    reasoning="Reasoning text",  # optional
    reasoning_details={"key": "value"}  # optional, will be JSON encoded
)
```

### READ
```python
# Get all messages for a chat
messages = message_model.get_messages(chat_id)

# Get single message by ID
message = message_model.get_message_by_id(message_id)

# Get messages formatted for API call (includes reasoning_details)
api_messages = message_model.get_chat_messages_for_api(chat_id)
```

### UPDATE
```python
message_model.update_message(
    message_id,
    content="Updated content",
    reasoning="Updated reasoning",
    reasoning_details={"new": "details"}
)
```

### DELETE
```python
# Delete single message
message_model.delete_message(message_id)

# Delete all messages for a chat
count = message_model.delete_chat_messages(chat_id)
```

## Database Setup

To initialize the database tables:

```python
from app.config.database import create_tables

create_tables()
```

## Usage Example

```python
from app.models import ChatModel, MessageModel

# Initialize models
chat_model = ChatModel()
message_model = MessageModel()

# Create a new chat
chat_id = chat_model.create_chat(
    user_id="user-123",
    title="My Conversation"
)

# Add messages
message_model.create_message(
    chat_id=chat_id,
    role="user",
    content="Hello!"
)

message_model.create_message(
    chat_id=chat_id,
    role="assistant",
    content="Hi there!",
    reasoning="Greeting response"
)

# Retrieve chat and messages
chat = chat_model.get_chat_by_id(chat_id)
messages = message_model.get_messages(chat_id)

# Update chat
chat_model.update_chat(chat_id, title="Updated Title")

# Archive chat
chat_model.archive_chat(chat_id)
```
