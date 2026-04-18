"""Global session management for user state."""

# Global session - safe for single-threaded Tkinter apps
current_user = {
    'user_id': None,
    'role_id': None,
    'name': None
}

def set_user(user_id, role_id, name=None):
    current_user['user_id'] = user_id
    current_user['role_id'] = role_id
    current_user['name'] = name or f"User {user_id}"

def get_user():
    return current_user

def clear_user():
    current_user['user_id'] = None
    current_user['role_id'] = None
    current_user['name'] = None

