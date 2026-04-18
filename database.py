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

# Default video path used by the admin Training form
DEFAULT_VIDEO_PATH = "assets/videos/sample.mp4"

# Pre-defined categories (admin may still type a custom one)
DEFAULT_CATEGORIES = [
    "Customer Greeting",
    "Complaint Handling",
    "Upselling",
    "Product Knowledge",
    "Problem Resolution",
    "General",
]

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


def _add_column_if_missing(table, column, ddl):
    """Helper: add column to existing table if it isn't there yet (MySQL)."""
    try:
        cursor.execute(
            """
            SELECT COUNT(*) FROM information_schema.columns
            WHERE table_schema = %s AND table_name = %s AND column_name = %s
            """,
            (DB_CONFIG['database'], table, column),
        )
        exists = cursor.fetchone()[0]
        if not exists:
            cursor.execute(f"ALTER TABLE `{table}` ADD COLUMN {ddl}")
    except Error as e:
        print(f"Warn (alter {table}.{column}): {e}")


def init_db():
    conn = get_connection()
    if not conn:
        return

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS roles (
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(50),
        created_by INT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_by INT NULL,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        deleted_at TIMESTAMP NULL
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(255),
        first_name VARCHAR(100) NULL,
        last_name VARCHAR(100) NULL,
        phone VARCHAR(50) NULL,
        address VARCHAR(500) NULL,
        email VARCHAR(255) UNIQUE,
        password VARCHAR(255),
        role_id INT,
        accepted_terms TINYINT(1) DEFAULT 0,
        created_by INT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_by INT NULL,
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
        status VARCHAR(30) DEFAULT 'active',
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
        pause_duration INT DEFAULT 10,
        question TEXT,
        question_type VARCHAR(20) DEFAULT 'open',
        choice_a VARCHAR(255) NULL,
        choice_b VARCHAR(255) NULL,
        choice_c VARCHAR(255) NULL,
        choice_d VARCHAR(255) NULL,
        correct_choice VARCHAR(1) NULL,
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
        is_correct TINYINT(1) NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS audit_trails (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT,
        table_name VARCHAR(50),
        record_id INT,
        action VARCHAR(30),
        old_value TEXT,
        new_value TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS login_logs (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NULL,
        email_attempted VARCHAR(255) NULL,
        login_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        logout_time TIMESTAMP NULL,
        ip_address VARCHAR(45),
        status VARCHAR(30)
    )
    """)
    conn.commit()

    # Make sure existing installations get the new columns (safe no-ops otherwise)
    _add_column_if_missing('users', 'first_name', 'first_name VARCHAR(100) NULL')
    _add_column_if_missing('users', 'last_name', 'last_name VARCHAR(100) NULL')
    _add_column_if_missing('users', 'phone', 'phone VARCHAR(50) NULL')
    _add_column_if_missing('users', 'address', 'address VARCHAR(500) NULL')
    _add_column_if_missing('users', 'accepted_terms', 'accepted_terms TINYINT(1) DEFAULT 0')

    _add_column_if_missing('pause_questions', 'pause_duration', 'pause_duration INT DEFAULT 10')
    _add_column_if_missing('pause_questions', 'question_type', "question_type VARCHAR(20) DEFAULT 'open'")
    _add_column_if_missing('pause_questions', 'choice_a', 'choice_a VARCHAR(255) NULL')
    _add_column_if_missing('pause_questions', 'choice_b', 'choice_b VARCHAR(255) NULL')
    _add_column_if_missing('pause_questions', 'choice_c', 'choice_c VARCHAR(255) NULL')
    _add_column_if_missing('pause_questions', 'choice_d', 'choice_d VARCHAR(255) NULL')
    _add_column_if_missing('pause_questions', 'correct_choice', 'correct_choice VARCHAR(1) NULL')

    _add_column_if_missing('trainings', 'status', "status VARCHAR(30) DEFAULT 'active'")
    _add_column_if_missing('trainee_answers', 'is_correct', 'is_correct TINYINT(1) NULL')

    _add_column_if_missing('login_logs', 'email_attempted', 'email_attempted VARCHAR(255) NULL')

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


def seed_superadmin():
    """Ensure exactly one superadmin exists (created on first startup).

    Default credentials: superadmin@system.local / Super@dmin1
    Password is stored using the same hashing helper as auth.py.
    """
    conn = get_connection()
    if not conn:
        return
    from auth import hash_password  # local import to avoid cycles at module load
    cursor.execute(
        "SELECT COUNT(*) FROM users WHERE role_id=3 AND (deleted_at IS NULL)"
    )
    if cursor.fetchone()[0] == 0:
        cursor.execute(
            """
            INSERT INTO users (name, first_name, last_name, email, password,
                               role_id, accepted_terms)
            VALUES (%s, %s, %s, %s, %s, 3, 1)
            """,
            (
                "Super Admin",
                "Super",
                "Admin",
                "superadmin@system.local",
                hash_password("Super@dmin1"),
            ),
        )
        conn.commit()


# Init on import
get_connection()
