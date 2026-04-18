import csv
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

from audit import log_action
from auth import hash_password, password_strength
from database import cursor, conn
from session import get_user


ROLE_LABELS = {1: "User", 2: "Admin", 3: "Super Admin"}


class UserManager:
    """Super-admin only screen: manage users, create admins, view analytics, export CSV."""

    def __init__(self, parent_frame):
        self.current_user_id = get_user()["user_id"]

        self.outer = tk.Frame(parent_frame)
        self.outer.pack(fill=tk.BOTH, expand=True)

        nb = ttk.Notebook(self.outer)
        nb.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.user_frame = tk.Frame(nb, bg="#f9fafb")
        nb.add(self.user_frame, text="Users")

        self.analytics_frame = tk.Frame(nb, bg="#f9fafb")
        nb.add(self.analytics_frame, text="User Analytics")

        self._build_users_tab()
        self._build_analytics_tab()

    # ==========================================================
    # Users tab
    # ==========================================================
    def _build_users_tab(self):
        parent = self.user_frame

        title_frame = tk.Frame(parent, bg="#f9fafb")
        title_frame.pack(fill="x", padx=10, pady=5)
        tk.Label(
            title_frame,
            text="User Management",
            bg="#f9fafb",
            font=("Arial", 14, "bold"),
            fg="#1e3a8a",
        ).pack(side=tk.LEFT)
        tk.Label(
            title_frame,
            text="(Super Admin only)",
            bg="#f9fafb",
            font=("Arial", 9, "italic"),
            fg="#555",
        ).pack(side=tk.LEFT, padx=10)

        # --- Search + filter ---
        filter_frame = tk.Frame(parent, bg="#f9fafb")
        filter_frame.pack(fill="x", padx=10, pady=5)
        tk.Label(filter_frame, text="Search:", bg="#f9fafb").pack(side=tk.LEFT)
        self.entry_search = tk.Entry(filter_frame, width=25)
        self.entry_search.pack(side=tk.LEFT, padx=5)
        self.entry_search.bind("<KeyRelease>", lambda *_: self.load_users())

        tk.Label(filter_frame, text="Role:", bg="#f9fafb").pack(side=tk.LEFT, padx=(10, 2))
        self.cmb_role = ttk.Combobox(
            filter_frame,
            values=["All", "User", "Admin", "Super Admin"],
            state="readonly",
            width=12,
        )
        self.cmb_role.current(0)
        self.cmb_role.pack(side=tk.LEFT)
        self.cmb_role.bind("<<ComboboxSelected>>", lambda *_: self.load_users())

        self.var_deleted = tk.IntVar(value=0)
        tk.Checkbutton(
            filter_frame,
            text="Show deleted",
            variable=self.var_deleted,
            bg="#f9fafb",
            command=self.load_users,
        ).pack(side=tk.LEFT, padx=10)

        tk.Button(filter_frame, text="Refresh", command=self.load_users).pack(side=tk.RIGHT)

        # --- Table ---
        cols = ("ID", "Name", "Email", "Phone", "Role", "Status", "Created")
        self.tree = ttk.Treeview(parent, columns=cols, show="headings", height=14)
        for c in cols:
            self.tree.heading(c, text=c, command=lambda cc=c: self._sort_by(cc, False))
            self.tree.column(c, width=110)
        self.tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # --- Buttons ---
        btn_frame = tk.Frame(parent, bg="#f9fafb")
        btn_frame.pack(pady=10)
        tk.Button(btn_frame, text="+ Create Admin", bg="#1565c0", fg="white",
                  command=self._create_admin).pack(side=tk.LEFT, padx=3)
        tk.Button(btn_frame, text="Promote to Admin",
                  command=self.promote_admin).pack(side=tk.LEFT, padx=3)
        tk.Button(btn_frame, text="Demote to User",
                  command=self.demote_user).pack(side=tk.LEFT, padx=3)
        tk.Button(btn_frame, text="Soft-delete", fg="white", bg="#b00020",
                  command=self.delete_user).pack(side=tk.LEFT, padx=3)
        tk.Button(btn_frame, text="Restore",
                  command=self.restore_user).pack(side=tk.LEFT, padx=3)
        tk.Button(btn_frame, text="Export CSV", bg="#1e3a8a", fg="white",
                  command=self._export_users_csv).pack(side=tk.LEFT, padx=10)

        self.load_users()

    def load_users(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        q = """
            SELECT id, name, email, phone, role_id, deleted_at, created_at
            FROM users WHERE 1=1
        """
        params = []

        if not self.var_deleted.get():
            q += " AND deleted_at IS NULL"

        role_sel = self.cmb_role.get()
        role_map = {"User": 1, "Admin": 2, "Super Admin": 3}
        if role_sel in role_map:
            q += " AND role_id=%s"
            params.append(role_map[role_sel])

        search = self.entry_search.get().strip()
        if search:
            q += " AND (name LIKE %s OR email LIKE %s OR phone LIKE %s)"
            s = f"%{search}%"
            params.extend([s, s, s])

        q += " ORDER BY created_at DESC"
        cursor.execute(q, params)

        for row in cursor.fetchall():
            uid, name, email, phone, role_id, deleted_at, created_at = row
            role = ROLE_LABELS.get(role_id, "?")
            status = "Deleted" if deleted_at else "Active"
            self.tree.insert("", "end", values=(uid, name, email, phone, role, status, created_at))

    def _sort_by(self, col, reverse):
        data = [(self.tree.set(k, col), k) for k in self.tree.get_children("")]
        try:
            data.sort(key=lambda t: int(t[0]), reverse=reverse)
        except ValueError:
            data.sort(key=lambda t: str(t[0]).lower(), reverse=reverse)
        for idx, (_, k) in enumerate(data):
            self.tree.move(k, "", idx)
        self.tree.heading(col, command=lambda: self._sort_by(col, not reverse))

    def _selected_user(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showerror("Error", "Select a user")
            return None
        vals = self.tree.item(sel[0])["values"]
        return int(vals[0])

    # ---------- Role changes ----------
    def promote_admin(self):
        uid = self._selected_user()
        if uid is None:
            return
        if uid == self.current_user_id:
            messagebox.showerror("Error", "Cannot change your own role")
            return
        cursor.execute("SELECT name, role_id FROM users WHERE id=%s", (uid,))
        name, role_id = cursor.fetchone()
        if role_id == 3:
            messagebox.showerror("Error", "There can only be one Super Admin")
            return
        if not messagebox.askyesno("Confirm promotion",
                                   f"Promote '{name}' to Admin?"):
            return
        cursor.execute(
            "UPDATE users SET role_id=2, updated_by=%s WHERE id=%s",
            (self.current_user_id, uid),
        )
        conn.commit()
        log_action(self.current_user_id, "users", uid, "PROMOTE_TO_ADMIN",
                   old_value=str(role_id), new_value="2")
        self.load_users()

    def demote_user(self):
        uid = self._selected_user()
        if uid is None:
            return
        if uid == self.current_user_id:
            messagebox.showerror("Error", "Cannot change your own role")
            return
        cursor.execute("SELECT name, role_id FROM users WHERE id=%s", (uid,))
        name, role_id = cursor.fetchone()
        if role_id == 3:
            messagebox.showerror("Error", "The Super Admin cannot be demoted")
            return
        if not messagebox.askyesno("Confirm demotion",
                                   f"Demote '{name}' to standard User?"):
            return
        cursor.execute(
            "UPDATE users SET role_id=1, updated_by=%s WHERE id=%s",
            (self.current_user_id, uid),
        )
        conn.commit()
        log_action(self.current_user_id, "users", uid, "DEMOTE_TO_USER",
                   old_value=str(role_id), new_value="1")
        self.load_users()

    def delete_user(self):
        uid = self._selected_user()
        if uid is None:
            return
        if uid == self.current_user_id:
            messagebox.showerror("Error", "Cannot delete yourself")
            return
        cursor.execute("SELECT name, role_id FROM users WHERE id=%s", (uid,))
        name, role_id = cursor.fetchone()
        if role_id == 3:
            messagebox.showerror("Error", "The Super Admin cannot be deleted")
            return
        if not messagebox.askyesno("Confirm delete",
                                   f"Soft-delete user '{name}'? This can be restored."):
            return
        cursor.execute(
            "UPDATE users SET deleted_at=%s, updated_by=%s WHERE id=%s",
            (datetime.now(), self.current_user_id, uid),
        )
        conn.commit()
        log_action(self.current_user_id, "users", uid, "DELETE")
        self.load_users()

    def restore_user(self):
        uid = self._selected_user()
        if uid is None:
            return
        cursor.execute(
            "UPDATE users SET deleted_at=NULL, updated_by=%s WHERE id=%s",
            (self.current_user_id, uid),
        )
        conn.commit()
        log_action(self.current_user_id, "users", uid, "RESTORE")
        self.load_users()

    # ---------- Create admin ----------
    def _create_admin(self):
        CreateAdminDialog(self.outer, self.current_user_id, on_saved=self.load_users)

    # ---------- Export CSV ----------
    def _export_users_csv(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV", "*.csv")]
        )
        if not path:
            return
        cursor.execute(
            """
            SELECT id, name, first_name, last_name, email, phone, address, role_id,
                   created_at, updated_at, deleted_at
            FROM users ORDER BY id
            """
        )
        rows = cursor.fetchall()
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["ID", "Name", "First", "Last", "Email", "Phone", "Address",
                        "Role", "Created", "Updated", "Deleted"])
            for r in rows:
                role = ROLE_LABELS.get(r[7], r[7])
                w.writerow([*r[:7], role, *r[8:]])
        log_action(self.current_user_id, "users", 0, "EXPORT_CSV", new_value=path)
        messagebox.showinfo("Exported", f"Saved {len(rows)} users to {path}")

    # ==========================================================
    # User analytics tab (super-admin exclusive)
    # ==========================================================
    def _build_analytics_tab(self):
        parent = self.analytics_frame

        top = tk.Frame(parent, bg="#f9fafb")
        top.pack(fill="x", padx=10, pady=8)
        tk.Label(
            top,
            text="Per-user performance summary",
            bg="#f9fafb",
            font=("Arial", 12, "bold"),
            fg="#1e3a8a",
        ).pack(side=tk.LEFT)
        tk.Button(top, text="Refresh", command=self._load_analytics).pack(side=tk.RIGHT, padx=4)
        tk.Button(
            top, text="Export CSV", bg="#1e3a8a", fg="white",
            command=self._export_analytics_csv,
        ).pack(side=tk.RIGHT, padx=4)

        cols = ("User", "Email", "Answered", "Correct", "Accuracy %", "Last answer")
        self.tv_analytics = ttk.Treeview(parent, columns=cols, show="headings", height=18)
        for c in cols:
            self.tv_analytics.heading(c, text=c)
            self.tv_analytics.column(c, width=140)
        self.tv_analytics.pack(fill="both", expand=True, padx=10, pady=10)

        self._load_analytics()

    def _analytics_rows(self):
        cursor.execute(
            """
            SELECT u.name, u.email,
                   COUNT(ta.id) AS answered,
                   SUM(CASE WHEN ta.is_correct=1 THEN 1 ELSE 0 END) AS correct,
                   MAX(ta.created_at) AS last_answer
            FROM users u
            LEFT JOIN trainee_answers ta ON ta.user_id = u.id
            WHERE u.deleted_at IS NULL
            GROUP BY u.id, u.name, u.email
            ORDER BY answered DESC
            """
        )
        out = []
        for name, email, answered, correct, last in cursor.fetchall():
            answered = answered or 0
            correct = correct or 0
            accuracy = f"{(correct / answered * 100):.1f}" if answered else "0.0"
            out.append((name, email, answered, correct, accuracy, last or "-"))
        return out

    def _load_analytics(self):
        for i in self.tv_analytics.get_children():
            self.tv_analytics.delete(i)
        for row in self._analytics_rows():
            self.tv_analytics.insert("", "end", values=row)

    def _export_analytics_csv(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV", "*.csv")]
        )
        if not path:
            return
        rows = self._analytics_rows()
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["User", "Email", "Answered", "Correct", "Accuracy %", "Last answer"])
            for r in rows:
                w.writerow(r)
        log_action(self.current_user_id, "users", 0, "EXPORT_USER_ANALYTICS",
                   new_value=path)
        messagebox.showinfo("Exported", f"Saved {len(rows)} rows to {path}")


class CreateAdminDialog(tk.Toplevel):
    """Only the super-admin reaches here; creates an Admin user directly."""

    def __init__(self, parent, creator_id, on_saved=None):
        super().__init__(parent)
        self.title("Create Admin")
        self.geometry("380x420")
        self.creator_id = creator_id
        self.on_saved = on_saved

        tk.Label(self, text="New Admin Account", font=("Arial", 13, "bold")).pack(pady=10)

        form = tk.Frame(self)
        form.pack(fill="both", expand=True, padx=20)

        def row(label):
            tk.Label(form, text=label, anchor="w").pack(fill="x")
            e = tk.Entry(form)
            e.pack(fill="x", pady=(0, 6))
            return e

        self.e_first = row("First name *")
        self.e_last = row("Last name *")
        self.e_phone = row("Phone")
        self.e_email = row("Email *")

        tk.Label(form, text="Password *", anchor="w").pack(fill="x")
        self.e_pw = tk.Entry(form, show="*")
        self.e_pw.pack(fill="x", pady=(0, 2))
        self.e_pw.bind("<KeyRelease>", self._upd)
        self.lbl_strength = tk.Label(form, text="Strength: —", anchor="w",
                                     font=("Arial", 9))
        self.lbl_strength.pack(fill="x", pady=(0, 6))

        tk.Button(self, text="Create Admin", bg="#1565c0", fg="white",
                  command=self.submit).pack(pady=10, fill="x", padx=20)

    def _upd(self, *_):
        score, label, colour = password_strength(self.e_pw.get())
        self.lbl_strength.config(text=f"Strength: {label}", fg=colour)

    def submit(self):
        first = self.e_first.get().strip()
        last = self.e_last.get().strip()
        phone = self.e_phone.get().strip()
        email = self.e_email.get().strip()
        pw = self.e_pw.get()
        if not all([first, last, email, pw]):
            messagebox.showerror("Error", "Fields marked * are required")
            return
        if "@" not in email:
            messagebox.showerror("Error", "Invalid email")
            return
        score, _, _ = password_strength(pw)
        if score < 3:
            messagebox.showerror("Weak password", "Please choose a stronger password")
            return
        cursor.execute("SELECT 1 FROM users WHERE email=%s", (email,))
        if cursor.fetchone():
            messagebox.showerror("Error", "Email already registered")
            return
        cursor.execute(
            """
            INSERT INTO users (name, first_name, last_name, phone, email,
                               password, role_id, accepted_terms, created_by)
            VALUES (%s, %s, %s, %s, %s, %s, 2, 1, %s)
            """,
            (f"{first} {last}", first, last, phone, email,
             hash_password(pw), self.creator_id),
        )
        conn.commit()
        log_action(self.creator_id, "users", cursor.lastrowid, "CREATE_ADMIN",
                   new_value=email)
        messagebox.showinfo("Created", "Admin account created")
        if self.on_saved:
            self.on_saved()
        self.destroy()
