import mysql.connector
from mysql.connector import Error
from datetime import datetime

# ====== MYSQL CONFIG - UPDATE THESE ======
DB_CONFIG = {
    'host': 'localhost',
    'port': 3306,
    'user': 'root',
    'password': '',
    'database': 'customer_service_db'
}

conn = None
cursor = None

def get_connection():
    global conn, cursor
    if conn is None or not conn.is_connected():
        try:
            conn = mysql.connector.connect(**DB_CONFIG)
            cursor = conn.cursor()
            print("MySQL connected!")
        except Error as e:
            print(f"Error: {e}")
            return None
    return conn

def init_db():
    conn = get_connection()
    if not conn:
        return

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS roles (
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(50),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        deleted_at TIMESTAMP NULL
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(255),
        email VARCHAR(255) UNIQUE,
        password VARCHAR(255),
        role_id INT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        deleted_at TIMESTAMP NULL,
        FOREIGN KEY (role_id) REFERENCES roles(id)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS trainings (
        id INT AUTO_INCREMENT PRIMARY KEY,
        title VARCHAR(255),
        category VARCHAR(100),
        media_path VARCHAR(500),
        created_by INT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_by INT,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        deleted_at TIMESTAMP NULL
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS pause_questions (
        id INT AUTO_INCREMENT PRIMARY KEY,
        training_id INT,
        pause_time INT,
        question TEXT,
        created_by INT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_by INT,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        deleted_at TIMESTAMP NULL
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS trainee_answers (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT,
        training_id INT,
        pause_time INT,
        question TEXT,
        answer TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS audit_trails (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT,
        table_name VARCHAR(50),
        record_id INT,
        action VARCHAR(20),
        old_value TEXT,
        new_value TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS login_logs (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT,
        login_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        logout_time TIMESTAMP NULL,
        ip_address VARCHAR(45),
        status VARCHAR(20)
    )
    """)
    conn.commit()

def seed_roles():
    conn = get_connection()
    if not conn:
        return
    cursor.execute("SELECT COUNT(*) FROM roles")
    if cursor.fetchone()[0] == 0:
        roles = [('user',), ('admin',), ('superadmin',)]
        cursor.executemany("INSERT INTO roles (name) VALUES (%s)", roles)
        conn.commit()

# Init on import
get_connection()

