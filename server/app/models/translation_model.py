"""Saved translations scoped to the browser session owner."""
import uuid
from app.config.database import Database


class TranslationModel:
    def __init__(self):
        self.connection = Database().get_connection()

    @staticmethod
    def serialize(row):
        return {'id': row[0], 'source_text': row[1], 'text': row[2],
                'source': row[3], 'target': row[4], 'provider': row[5],
                'created_at': row[6].isoformat(timespec='microseconds') + 'Z'}

    def save(self, user_id, source_text, translated_text, provider):
        translation_id = str(uuid.uuid4())
        try:
            with self.connection.cursor() as cursor:
                cursor.execute('''INSERT INTO translations
                    (id, user_id, source_text, translated_text, provider, created_at)
                    VALUES (%s, %s, %s, %s, %s, UTC_TIMESTAMP(6))''',
                    (translation_id, user_id, source_text, translated_text, provider))
            self.connection.commit()
        except Exception:
            self.connection.rollback()
            raise
        return translation_id

    def get(self, user_id, translation_id):
        with self.connection.cursor() as cursor:
            cursor.execute('''SELECT id, source_text, translated_text, source_language,
                target_language, provider, created_at FROM translations
                WHERE id = %s AND user_id = %s''', (translation_id, user_id))
            row = cursor.fetchone()
        return self.serialize(row) if row else None

    def list(self, user_id, query='', offset=0, limit=20):
        values = [user_id]
        where = 'user_id = %s'
        if query:
            # Use a separate escape character so searches for %, _ and ! are literal.
            pattern = '%' + query.replace('!', '!!').replace('%', '!%').replace('_', '!_') + '%'
            where += " AND (source_text LIKE %s ESCAPE '!' OR translated_text LIKE %s ESCAPE '!')"
            values.extend([pattern, pattern])
        values.extend([limit + 1, offset])
        with self.connection.cursor() as cursor:
            cursor.execute(f'''SELECT id, LEFT(source_text, 160), LEFT(translated_text, 160),
                source_language, target_language, provider, created_at FROM translations
                WHERE {where} ORDER BY created_at DESC, id DESC LIMIT %s OFFSET %s''', values)
            rows = cursor.fetchall()
        return [self.serialize(row) for row in rows[:limit]], len(rows) > limit
