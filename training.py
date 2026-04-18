from database import cursor, conn
from datetime import datetime

def add_training(title, category, media_path, user_id):
    cursor.execute("""
    INSERT INTO trainings (title, category, media_path, created_by, created_at)
    VALUES (?, ?, ?, ?, ?)
    """, (title, category, media_path, user_id, datetime.now()))
    conn.commit()


def add_pause_question(training_id, pause_time, question, user_id):
    cursor.execute("""
    INSERT INTO pause_questions 
    (training_id, pause_time, question, created_by, created_at)
    VALUES (?, ?, ?, ?, datetime('now'))
    """, (training_id, pause_time, question, user_id))
    conn.commit()


def get_trainings():
    cursor.execute("SELECT * FROM trainings WHERE deleted_at IS NULL")
    return cursor.fetchall()