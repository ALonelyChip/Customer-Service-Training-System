import tkinter as tk
from tkinter import messagebox
from database import cursor, conn
from session import set_user

class LoginApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Login")
        self.root.geometry("300x250")

        tk.Label(root, text="Email").pack()
        self.email = tk.Entry(root)
        self.email.pack()

        tk.Label(root, text="Password").pack()
        self.password = tk.Entry(root, show="*")
        self.password.pack()

        tk.Button(root, text="Login", command=self.login).pack(pady=5)
        tk.Button(root, text="Register", command=self.register).pack(pady=5)

    def login(self):
        cursor.execute("""
        SELECT id, role_id, name FROM users 
        WHERE email=%s AND password=%s AND (deleted_at IS NULL OR deleted_at = '0000-00-00 00:00:00')
        """, (self.email.get(), self.password.get()))

        user = cursor.fetchone()

        if user:
            user_id, role_id, name = user
            set_user(user_id, role_id, name)
            messagebox.showinfo("Success", f"Welcome, {name}!")

            self.root.destroy()

            import main_window
            root = tk.Tk()
            main_window.MainWindow(root)
            root.mainloop()

        else:
            messagebox.showerror("Error", "Invalid login")

    def register(self):
        from tkinter import simpledialog
        role_text = simpledialog.askstring("Role", "Enter role (user/admin/superadmin):", initialvalue="user")
        role_text = role_text.lower().strip()
        
        role_map = {'user': 1, 'admin': 2, 'superadmin': 3}
        role_id = role_map.get(role_text, 1)
        role_name = list(role_map.keys())[list(role_map.values()).index(role_id)]
        
        cursor.execute("""
        INSERT INTO users (name, email, password, role_id) 
        VALUES (%s, %s, %s, %s)
        """, (self.email.get().split('@')[0].title(), self.email.get(), self.password.get(), role_id))
        conn.commit()

        messagebox.showinfo("Success", f"Registered {role_name.capitalize()}. Login now.")

if __name__ == "__main__":
    root = tk.Tk()
    LoginApp(root)
    root.mainloop()

