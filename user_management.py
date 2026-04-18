import tkinter as tk
from tkinter import ttk, messagebox
from database import cursor, conn
from session import get_user
from audit import log_action
from datetime import datetime

class UserManager:
    def __init__(self, parent_frame):
        self.frame = tk.Frame(parent_frame)
        self.frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        self.current_user_id = get_user()['user_id']
        
        tk.Label(self.frame, text="User Management (SuperAdmin Only)", font=("Arial", 16, "bold")).pack(pady=10)
        
        # Users table
        columns = ('ID', 'Name', 'Email', 'Role', 'Actions')
        self.tree = ttk.Treeview(self.frame, columns=columns, show='headings', height=15)
        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=120)
        self.tree.pack(fill=tk.BOTH, expand=True, pady=10)
        
        # Buttons
        btn_frame = tk.Frame(self.frame)
        btn_frame.pack(pady=10)
        
        tk.Button(btn_frame, text="Promote to Admin", command=self.promote_admin).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Demote to User", command=self.demote_user).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Delete User", fg="red", command=self.delete_user).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Refresh", command=self.load_users).pack(side=tk.LEFT, padx=5)
        
        self.load_users()

    def load_users(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        cursor.execute("""
            SELECT id, name, email, CASE 
                WHEN role_id=1 THEN 'User'
                WHEN role_id=2 THEN 'Admin' 
                WHEN role_id=3 THEN 'SuperAdmin'
            END as role 
            FROM users WHERE deleted_at IS NULL OR deleted_at = '0000-00-00 00:00:00'
        """)
        
        for row in cursor.fetchall():
            self.tree.insert('', 'end', values=row)

    def promote_admin(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showerror("Error", "Select user")
            return
            
        user_id = self.tree.item(selected[0])['values'][0]
        if user_id == self.current_user_id:
            messagebox.showerror("Error", "Cannot promote self")
            return
            
        cursor.execute("UPDATE users SET role_id=2 WHERE id=%s", (user_id,))
        conn.commit()
        log_action(self.current_user_id, 'users', user_id, 'PROMOTE_TO_ADMIN')
        messagebox.showinfo("Success", "Promoted to Admin")
        self.load_users()

    def demote_user(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showerror("Error", "Select user")
            return
            
        user_id = self.tree.item(selected[0])['values'][0]
        if user_id == self.current_user_id:
            messagebox.showerror("Error", "Cannot demote self")
            return
            
        cursor.execute("UPDATE users SET role_id=1 WHERE id=%s", (user_id,))
        conn.commit()
        log_action(self.current_user_id, 'users', user_id, 'DEMOTE_TO_USER')
        messagebox.showinfo("Success", "Demoted to User")
        self.load_users()

    def delete_user(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showerror("Error", "Select user")
            return
            
        user_id = self.tree.item(selected[0])['values'][0]
        if user_id == self.current_user_id:
            messagebox.showerror("Error", "Cannot delete self")
            return
            
        if not messagebox.askyesno("Confirm", "Soft-delete user?"):
            return
            
        cursor.execute("UPDATE users SET deleted_at=%s WHERE id=%s", (datetime.now(), user_id))
        conn.commit()
        log_action(self.current_user_id, 'users', user_id, 'DELETE')
        messagebox.showinfo("Success", "User soft-deleted")
        self.load_users()

