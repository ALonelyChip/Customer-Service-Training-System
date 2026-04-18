import csv
import tkinter as tk
from datetime import datetime, timedelta
from tkinter import filedialog, messagebox, ttk

from audit import log_action
from database import cursor
from session import get_user


class AuditUI:
    """Audit trail viewer with search, filter, sort, and CSV export."""

    def __init__(self, parent_frame):
        self.current_user = get_user()
        self.outer = tk.Frame(parent_frame, bg="#f9fafb")
        self.outer.pack(fill=tk.BOTH, expand=True)

        header = tk.Frame(self.outer, bg="#f9fafb")
        header.pack(fill="x", padx=10, pady=(10, 5))
        tk.Label(
            header,
            text="Audit Trails",
            bg="#f9fafb",
            font=("Arial", 16, "bold"),
            fg="#1e3a8a",
        ).pack(side=tk.LEFT)

        tk.Button(header, text="Refresh", command=self.load_audits).pack(side=tk.RIGHT, padx=4)
        tk.Button(
            header, text="Export CSV", bg="#1e3a8a", fg="white",
            command=self.export_csv,
        ).pack(side=tk.RIGHT, padx=4)

        # Filter bar
        filt = tk.Frame(self.outer, bg="#f9fafb")
        filt.pack(fill="x", padx=10, pady=5)

        tk.Label(filt, text="Search:", bg="#f9fafb").pack(side=tk.LEFT)
        self.entry_search = tk.Entry(filt, width=22)
        self.entry_search.pack(side=tk.LEFT, padx=4)
        self.entry_search.bind("<KeyRelease>", lambda *_: self.load_audits())

        tk.Label(filt, text="Table:", bg="#f9fafb").pack(side=tk.LEFT, padx=(10, 2))
        self.cmb_table = ttk.Combobox(
            filt, state="readonly", width=16,
            values=["All", "users", "trainings", "pause_questions",
                    "trainee_answers", "roles"],
        )
        self.cmb_table.current(0)
        self.cmb_table.pack(side=tk.LEFT)
        self.cmb_table.bind("<<ComboboxSelected>>", lambda *_: self.load_audits())

        tk.Label(filt, text="Action:", bg="#f9fafb").pack(side=tk.LEFT, padx=(10, 2))
        self.cmb_action = ttk.Combobox(
            filt, state="readonly", width=16,
            values=["All", "INSERT", "UPDATE", "DELETE", "RESTORE",
                    "EXPORT_CSV", "PROMOTE_TO_ADMIN", "DEMOTE_TO_USER",
                    "CREATE_ADMIN", "UPDATE_PROFILE"],
        )
        self.cmb_action.current(0)
        self.cmb_action.pack(side=tk.LEFT)
        self.cmb_action.bind("<<ComboboxSelected>>", lambda *_: self.load_audits())

        tk.Label(filt, text="Range:", bg="#f9fafb").pack(side=tk.LEFT, padx=(10, 2))
        self.cmb_range = ttk.Combobox(
            filt, state="readonly", width=14,
            values=["All time", "Today", "Last 7 days", "Last 30 days"],
        )
        self.cmb_range.current(0)
        self.cmb_range.pack(side=tk.LEFT)
        self.cmb_range.bind("<<ComboboxSelected>>", lambda *_: self.load_audits())

        # Treeview
        columns = ("ID", "User", "Table", "Record ID", "Action", "Old", "New", "Timestamp")
        self.tree = ttk.Treeview(self.outer, columns=columns, show="headings", height=18)
        for col in columns:
            self.tree.heading(col, text=col, command=lambda cc=col: self._sort_by(cc, False))
            self.tree.column(col, width=110)
        self.tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.load_audits()

    def _sort_by(self, col, reverse):
        data = [(self.tree.set(k, col), k) for k in self.tree.get_children("")]
        try:
            data.sort(key=lambda t: int(t[0]), reverse=reverse)
        except ValueError:
            data.sort(key=lambda t: str(t[0]).lower(), reverse=reverse)
        for idx, (_, k) in enumerate(data):
            self.tree.move(k, "", idx)
        self.tree.heading(col, command=lambda: self._sort_by(col, not reverse))

    def _build_query(self):
        q = """
            SELECT a.id, u.name, a.table_name, a.record_id, a.action,
                   a.old_value, a.new_value, a.created_at
            FROM audit_trails a
            LEFT JOIN users u ON a.user_id = u.id
            WHERE 1=1
        """
        params = []

        t = self.cmb_table.get()
        if t and t != "All":
            q += " AND a.table_name=%s"
            params.append(t)

        a = self.cmb_action.get()
        if a and a != "All":
            q += " AND a.action=%s"
            params.append(a)

        r = self.cmb_range.get()
        today = datetime.now()
        if r == "Today":
            q += " AND a.created_at >= %s"
            params.append(today.replace(hour=0, minute=0, second=0, microsecond=0))
        elif r == "Last 7 days":
            q += " AND a.created_at >= %s"
            params.append(today - timedelta(days=7))
        elif r == "Last 30 days":
            q += " AND a.created_at >= %s"
            params.append(today - timedelta(days=30))

        s = self.entry_search.get().strip()
        if s:
            q += (" AND (u.name LIKE %s OR a.table_name LIKE %s OR a.action LIKE %s "
                  "OR a.old_value LIKE %s OR a.new_value LIKE %s)")
            like = f"%{s}%"
            params.extend([like, like, like, like, like])

        q += " ORDER BY a.created_at DESC LIMIT 2000"
        return q, params

    def load_audits(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        q, params = self._build_query()
        cursor.execute(q, params)
        for row in cursor.fetchall():
            self.tree.insert("", "end", values=row)

    def export_csv(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV", "*.csv")]
        )
        if not path:
            return
        q, params = self._build_query()
        cursor.execute(q, params)
        rows = cursor.fetchall()
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["ID", "User", "Table", "Record ID", "Action",
                        "Old value", "New value", "Timestamp"])
            for r in rows:
                w.writerow(r)
        log_action(
            self.current_user["user_id"], "audit_trails", 0, "EXPORT_CSV",
            new_value=path,
        )
        messagebox.showinfo("Exported", f"Saved {len(rows)} rows to {path}")
