import tkinter as tk
from tkinter import ttk
from database import cursor

class AuditUI:
    def __init__(self, parent_frame):
        self.frame = tk.Frame(parent_frame)
        self.frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

        tk.Label(self.frame, text="Audit Trails", font=("Arial", 16, "bold")).pack(pady=10)

        # Treeview for audit logs
        columns = ('ID', 'User', 'Table', 'Record ID', 'Action', 'Old Value', 'New Value', 'Timestamp')
        self.tree = ttk.Treeview(self.frame, columns=columns, show='headings', height=20)

        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=100)

        self.tree.pack(fill=tk.BOTH, expand=True, pady=10)

        # Refresh button
        tk.Button(self.frame, text="Refresh", command=self.load_audits).pack(pady=5)

        self.load_audits()

    def load_audits(self):
        # Clear tree
        for item in self.tree.get_children():
            self.tree.delete(item)

        cursor.execute("""
        SELECT a.id, u.name, a.table_name, a.record_id, a.action, 
               a.old_value, a.new_value, a.created_at
        FROM audit_trails a
        LEFT JOIN users u ON a.user_id = u.id
        ORDER BY a.created_at DESC
        LIMIT 1000
        """)

        for row in cursor.fetchall():
            self.tree.insert('', 'end', values=row)

