"""Request-scoped MySQL connections; importing the app never connects."""
import os
from pathlib import Path
import pymysql
from flask import g

class Database:
    def get_connection(self):
        if "database_connection" not in g:
            g.database_connection = pymysql.connect(
                host=os.getenv("DB_HOST", "localhost"),
                port=int(os.getenv("DB_PORT", "3306")),
                user=os.getenv("DB_USER"), password=os.getenv("DB_PASSWORD"),
                database=os.getenv("DB_NAME"), charset="utf8mb4",
                connect_timeout=10, read_timeout=30, write_timeout=30,
            )
        return g.database_connection

def close_database(error=None):
    connection = g.pop("database_connection", None)
    if connection is not None:
        connection.close()

def create_tables():
    connection = Database().get_connection()
    schema = Path(__file__).resolve().parents[2] / "database" / "schema.sql"
    with connection.cursor() as cursor:
        for statement in schema.read_text().split(";"):
            if statement.strip():
                cursor.execute(statement)
    connection.commit()
