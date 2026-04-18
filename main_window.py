import tkinter as tk
from tkinter import ttk, messagebox
from session import set_user, get_user, clear_user
from database import init_db, seed_roles, cursor

class MainWindow:
    def __init__(self, root):
        self.root = root
        self.root.title("Customer Service System")
        self.root.geometry("1000x700")
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

        # Notebook for tabs
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.user_id = None
        self.role_id = None
        self.load_tabs()

    def load_tabs(self):
        user = get_user()
        self.user_id = user['user_id']
        self.role_id = user['role_id']

        # Always add Trainee tab
        self.trainee_frame = tk.Frame(self.notebook)
        self.notebook.add(self.trainee_frame, text="Trainings")
        self.init_trainee_tab()

        if self.role_id >= 2:  # admin(2)+superadmin(3)
            self.admin_frame = tk.Frame(self.notebook)
            self.notebook.add(self.admin_frame, text="Admin")
            self.init_admin_tab()

        # SuperAdmin User Management tab
        if self.role_id == 3:
            self.user_frame = tk.Frame(self.notebook)
            self.notebook.add(self.user_frame, text="Users")
            self.init_user_tab()

        # Audit tab for all? or admin only
        self.audit_frame = tk.Frame(self.notebook)
        self.notebook.add(self.audit_frame, text="Audit")
        self.init_audit_tab()

    def init_trainee_tab(self):
        from trainee_ui import TraineeUI
        self.trainee_ui = TraineeUI(self.trainee_frame)

    def init_admin_tab(self):
        from admin_ui import AdminUI
        self.admin_ui = AdminUI(self.admin_frame)

    def init_user_tab(self):
        from user_management import UserManager
        self.user_manager = UserManager(self.user_frame)

    def init_audit_tab(self):
        from audit_ui import AuditUI
        self.audit_ui = AuditUI(self.audit_frame)

    def on_closing(self):
        clear_user()
        self.root.destroy()

# Test
if __name__ == "__main__":
    init_db()
    seed_roles()
    root = tk.Tk()
    MainWindow(root)
    root.mainloop()

