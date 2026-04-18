import tkinter as tk
from tkinter import ttk, messagebox

from session import get_user, clear_user
from database import init_db, seed_roles, cursor, conn
from audit import log_action
from auth import log_logout, hash_password, password_strength

# Idle timeout (seconds) before auto-logout. Kept short so testers can see it.
SESSION_IDLE_SECONDS = 15 * 60  # 15 minutes


ROLE_NAMES = {1: "User", 2: "Admin", 3: "Super Admin"}
ROLE_COLORS = {1: "#2e7d32", 2: "#1565c0", 3: "#6a1b9a"}


class MainWindow:
    def __init__(self, root):
        self.root = root
        self.root.title("Customer Service Training System")
        self.root.geometry("1100x720")
        self.root.configure(bg="#f2f4f7")
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

        user = get_user()
        self.user_id = user["user_id"]
        self.role_id = user["role_id"]
        self.user_name = user["name"]

        self._build_header()

        # Notebook for tabs
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=(5, 10))

        self._idle_seconds = 0
        self._reset_idle_bindings()

        self.load_tabs()

        # start idle watcher
        self.root.after(1000, self._idle_tick)

    # ---------------- Header ----------------
    def _build_header(self):
        header = tk.Frame(self.root, bg="#1e3a8a", height=55)
        header.pack(fill="x")

        tk.Label(
            header,
            text="Customer Service Training System",
            bg="#1e3a8a",
            fg="white",
            font=("Arial", 13, "bold"),
        ).pack(side=tk.LEFT, padx=15, pady=10)

        right = tk.Frame(header, bg="#1e3a8a")
        right.pack(side=tk.RIGHT, padx=10, pady=8)

        role_name = ROLE_NAMES.get(self.role_id, "User")
        role_color = ROLE_COLORS.get(self.role_id, "#2e7d32")

        # Current account indicator (role + name)
        self.lbl_session = tk.Label(
            right,
            text=f"  {self.user_name}  ·  {role_name}  ",
            bg=role_color,
            fg="white",
            font=("Arial", 10, "bold"),
            padx=8,
            pady=3,
        )
        self.lbl_session.pack(side=tk.LEFT, padx=(0, 10))

        tk.Button(
            right, text="Account", command=self.open_account, bg="white"
        ).pack(side=tk.LEFT, padx=2)
        tk.Button(
            right,
            text="Log out",
            command=self.logout,
            bg="#b00020",
            fg="white",
        ).pack(side=tk.LEFT, padx=2)
        tk.Button(
            right,
            text="Exit",
            command=self.on_closing,
            bg="#333333",
            fg="white",
        ).pack(side=tk.LEFT, padx=2)

    # ---------------- Tabs ----------------
    def load_tabs(self):
        # Landing page (home) is always the first tab
        self.landing_frame = tk.Frame(self.notebook, bg="#f2f4f7")
        self.notebook.add(self.landing_frame, text="Home")
        self._build_landing()

        # Trainee tab (everyone sees it)
        self.trainee_frame = tk.Frame(self.notebook)
        self.notebook.add(self.trainee_frame, text="Trainings")
        from trainee_ui import TraineeUI
        self.trainee_ui = TraineeUI(self.trainee_frame)

        if self.role_id >= 2:
            self.admin_frame = tk.Frame(self.notebook)
            self.notebook.add(self.admin_frame, text="Admin")
            from admin_ui import AdminUI
            self.admin_ui = AdminUI(self.admin_frame)

        if self.role_id == 3:
            self.user_frame = tk.Frame(self.notebook)
            self.notebook.add(self.user_frame, text="Users")
            from user_management import UserManager
            self.user_manager = UserManager(self.user_frame)

        # Audit visible to admin + superadmin
        if self.role_id >= 2:
            self.audit_frame = tk.Frame(self.notebook)
            self.notebook.add(self.audit_frame, text="Audit Trail")
            from audit_ui import AuditUI
            self.audit_ui = AuditUI(self.audit_frame)

    def _build_landing(self):
        wrap = tk.Frame(self.landing_frame, bg="#f2f4f7")
        wrap.pack(fill="both", expand=True, padx=40, pady=30)

        tk.Label(
            wrap,
            text=f"Welcome back, {self.user_name}",
            bg="#f2f4f7",
            font=("Arial", 20, "bold"),
            fg="#1e3a8a",
        ).pack(anchor="w")
        tk.Label(
            wrap,
            text=f"You are signed in as {ROLE_NAMES.get(self.role_id, 'User')}.",
            bg="#f2f4f7",
            font=("Arial", 11),
            fg="#555",
        ).pack(anchor="w", pady=(2, 20))

        # Quick stats
        stats = tk.Frame(wrap, bg="#f2f4f7")
        stats.pack(fill="x", pady=10)

        cursor.execute("SELECT COUNT(*) FROM trainings WHERE deleted_at IS NULL")
        n_trainings = cursor.fetchone()[0]
        cursor.execute(
            "SELECT COUNT(*) FROM trainee_answers WHERE user_id=%s", (self.user_id,)
        )
        n_my_answers = cursor.fetchone()[0]
        cursor.execute(
            "SELECT COUNT(*) FROM trainee_answers WHERE user_id=%s AND is_correct=1",
            (self.user_id,),
        )
        n_my_correct = cursor.fetchone()[0]

        self._stat_card(stats, "Trainings Available", str(n_trainings), "#1565c0")
        self._stat_card(stats, "My Answers", str(n_my_answers), "#2e7d32")
        self._stat_card(stats, "My Correct Answers", str(n_my_correct), "#6a1b9a")

        # Personal analytics (my progress)
        tk.Label(
            wrap,
            text="My progress",
            bg="#f2f4f7",
            font=("Arial", 14, "bold"),
            fg="#1e3a8a",
        ).pack(anchor="w", pady=(25, 5))

        cursor.execute(
            """
            SELECT t.title,
                   COUNT(*) AS answered,
                   SUM(CASE WHEN ta.is_correct=1 THEN 1 ELSE 0 END) AS correct
            FROM trainee_answers ta
            LEFT JOIN trainings t ON t.id = ta.training_id
            WHERE ta.user_id=%s
            GROUP BY t.title
            ORDER BY answered DESC
            """,
            (self.user_id,),
        )
        rows = cursor.fetchall()

        cols = ("Training", "Questions answered", "Correct")
        tv = ttk.Treeview(wrap, columns=cols, show="headings", height=8)
        for c in cols:
            tv.heading(c, text=c)
            tv.column(c, width=220)
        tv.pack(fill="x")
        for r in rows:
            tv.insert("", "end", values=r)

    def _stat_card(self, parent, title, value, color):
        card = tk.Frame(parent, bg=color, padx=20, pady=15)
        card.pack(side=tk.LEFT, padx=10)
        tk.Label(card, text=value, bg=color, fg="white", font=("Arial", 22, "bold")).pack()
        tk.Label(card, text=title, bg=color, fg="white", font=("Arial", 10)).pack()

    # ---------------- Account page ----------------
    def open_account(self):
        AccountDialog(self.root, self.user_id)

    # ---------------- Idle timeout ----------------
    def _reset_idle_bindings(self):
        def reset(*_):
            self._idle_seconds = 0
        for seq in ("<Any-KeyPress>", "<Any-Button>", "<Motion>"):
            self.root.bind_all(seq, reset)

    def _idle_tick(self):
        self._idle_seconds += 1
        if self._idle_seconds >= SESSION_IDLE_SECONDS:
            messagebox.showinfo("Session timeout", "You were idle; logging out.")
            self.logout()
            return
        try:
            self.root.after(1000, self._idle_tick)
        except tk.TclError:
            pass

    # ---------------- Logout / exit ----------------
    def logout(self):
        try:
            log_logout(self.user_id)
        except Exception:
            pass
        clear_user()
        self.root.destroy()
        # re-open login
        from auth import LoginApp
        r = tk.Tk()
        LoginApp(r)
        r.mainloop()

    def on_closing(self):
        try:
            log_logout(self.user_id)
        except Exception:
            pass
        clear_user()
        self.root.destroy()


class AccountDialog(tk.Toplevel):
    """View/edit my personal information + change password."""

    def __init__(self, parent, user_id):
        super().__init__(parent)
        self.user_id = user_id
        self.title("My Account")
        self.geometry("420x520")
        self.configure(bg="#f2f4f7")

        cursor.execute(
            """
            SELECT name, first_name, last_name, phone, address, email, role_id
            FROM users WHERE id=%s
            """,
            (user_id,),
        )
        data = cursor.fetchone() or ("", "", "", "", "", "", 1)
        name, first, last, phone, addr, email, role_id = data

        tk.Label(
            self,
            text="My Account",
            bg="#f2f4f7",
            font=("Arial", 14, "bold"),
        ).pack(pady=(15, 5))
        tk.Label(
            self,
            text=f"Role: {ROLE_NAMES.get(role_id, 'User')}",
            bg="#f2f4f7",
            fg="#555",
        ).pack()

        form = tk.Frame(self, bg="#f2f4f7")
        form.pack(fill="both", expand=True, padx=25, pady=10)

        def row(label, value):
            tk.Label(form, text=label, bg="#f2f4f7", anchor="w").pack(fill="x")
            e = tk.Entry(form)
            e.insert(0, value or "")
            e.pack(fill="x", pady=(0, 6))
            return e

        self.e_first = row("First name", first)
        self.e_last = row("Last name", last)
        self.e_phone = row("Phone", phone)
        self.e_address = row("Address", addr)
        self.e_email = row("Email", email)
        self.e_email.config(state="readonly")  # email cannot be changed from here

        tk.Label(form, text="New password (leave blank to keep)", bg="#f2f4f7", anchor="w").pack(fill="x")
        self.e_pw = tk.Entry(form, show="*")
        self.e_pw.pack(fill="x", pady=(0, 2))
        self.lbl_strength = tk.Label(form, text="Strength: —", bg="#f2f4f7", anchor="w", font=("Arial", 9))
        self.lbl_strength.pack(fill="x", pady=(0, 6))
        self.e_pw.bind(
            "<KeyRelease>",
            lambda *_: self._update_strength(),
        )

        tk.Button(
            self,
            text="Save",
            bg="#1e3a8a",
            fg="white",
            command=self.save,
        ).pack(pady=15, fill="x", padx=25)

    def _update_strength(self):
        score, label, colour = password_strength(self.e_pw.get())
        self.lbl_strength.config(text=f"Strength: {label}", fg=colour)

    def save(self):
        first = self.e_first.get().strip()
        last = self.e_last.get().strip()
        phone = self.e_phone.get().strip()
        addr = self.e_address.get().strip()
        new_pw = self.e_pw.get()

        if not first or not last:
            messagebox.showerror("Error", "First and last name are required")
            return

        full_name = f"{first} {last}"
        if new_pw:
            score, _, _ = password_strength(new_pw)
            if score < 3:
                messagebox.showerror(
                    "Weak password",
                    "Please choose a stronger password (mix case, digits, symbols, 8+ chars)",
                )
                return
            cursor.execute(
                """
                UPDATE users SET name=%s, first_name=%s, last_name=%s,
                phone=%s, address=%s, password=%s, updated_by=%s
                WHERE id=%s
                """,
                (full_name, first, last, phone, addr, hash_password(new_pw),
                 self.user_id, self.user_id),
            )
        else:
            cursor.execute(
                """
                UPDATE users SET name=%s, first_name=%s, last_name=%s,
                phone=%s, address=%s, updated_by=%s
                WHERE id=%s
                """,
                (full_name, first, last, phone, addr, self.user_id, self.user_id),
            )
        conn.commit()
        log_action(self.user_id, "users", self.user_id, "UPDATE_PROFILE")
        messagebox.showinfo("Saved", "Account updated")
        self.destroy()


# Test
if __name__ == "__main__":
    init_db()
    seed_roles()
    root = tk.Tk()
    MainWindow(root)
    root.mainloop()
