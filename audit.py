from datetime import datetime
from database import cursor, conn

def log_action(user_id, table_name, record_id, action, old_value=None, new_value=None):
    cursor.execute("""
        INSERT INTO audit_trails (user_id, table_name, record_id, action, old_value, new_value, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    """, (user_id, table_name, record_id, action, str(old_value or ''), str(new_value or ''), datetime.now()))
    conn.commit()

