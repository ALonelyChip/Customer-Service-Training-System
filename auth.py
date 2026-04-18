import hashlib
import re
import socket
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk

from database import cursor, conn
from session import set_user


# ---------------- Password helpers ----------------

def hash_password(password: str) -> str:
    """SHA-256 hash with a fixed salt. Good enough for this training project;
    NEVER store raw passwords in the users table."""
    salt = "cstrain::v1"
    return hashlib.sha256((salt + password).encode("utf-8")).hexdigest()


def password_strength(pw: str):
    """Return (score 0-5, label, colour). Score breakdown:
    +1 length>=8, +1 upper, +1 lower, +1 digit, +1 symbol."""
    score = 0
    if len(pw) >= 8:
        score += 1
    if re.search(r"[A-Z]", pw):
        score += 1
    if re.search(r"[a-z]", pw):
        score += 1
    if re.search(r"\d", pw):
        score += 1
    if re.search(r"[^A-Za-z0-9]", pw):
        score += 1
    labels = {
        0: ("Too short", "#b00020"),
        1: ("Very weak", "#b00020"),
        2: ("Weak", "#ff6f00"),
        3: ("Fair", "#f9a825"),
        4: ("Strong", "#2e7d32"),
        5: ("Very strong", "#1b5e20"),
    }
    label, colour = labels[score]
    return score, label, colour


def _client_ip():
    try:
        return socket.gethostbyname(socket.gethostname())
    except Exception:
        return "0.0.0.0"


def log_login_attempt(user_id, email, status):
    cursor.execute(
        """
        INSERT INTO login_logs (user_id, email_attempted, ip_address, status)
        VALUES (%s, %s, %s, %s)
        """,
        (user_id, email, _client_ip(), status),
    )
    conn.commit()


def log_logout(user_id):
    cursor.execute(
        """
        UPDATE login_logs SET logout_time=%s
        WHERE user_id=%s AND logout_time IS NULL
        ORDER BY login_time DESC LIMIT 1
        """,
        (datetime.now(), user_id),
    )
    conn.commit()


# ---------------- Login UI ----------------

TERMS_TEXT = (
    "By creating an account you agree to use this training system responsibly, "
    "complete assigned modules honestly, and consent to the recording of your "
    "progress and answers for training evaluation purposes. Your personal data "
    "will only be used inside this system."
)


class LoginApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Customer Service Training — Login")
        self.root.geometry("420x360")
        self.root.configure(bg="#f2f4f7")

        header = tk.Frame(root, bg="#1e3a8a", height=70)
        header.pack(fill="x")
        tk.Label(
            header,
            text="Customer Service Training System",
            bg="#1e3a8a",
            fg="white",
            font=("Arial", 14, "bold"),
        ).pack(pady=20)

        body = tk.Frame(root, bg="#f2f4f7")
        body.pack(fill="both", expand=True, padx=25, pady=15)

        tk.Label(body, text="Email", bg="#f2f4f7", anchor="w").pack(fill="x")
        self.email = tk.Entry(body)
        self.email.pack(fill="x", pady=(0, 10))

        tk.Label(body, text="Password", bg="#f2f4f7", anchor="w").pack(fill="x")
        self.password = tk.Entry(body, show="*")
        self.password.pack(fill="x", pady=(0, 15))

        tk.Button(
            body,
            text="Login",
            bg="#1e3a8a",
            fg="white",
            font=("Arial", 11, "bold"),
            command=self.login,
        ).pack(fill="x", pady=4)
        tk.Button(body, text="Register as User", command=self.open_register).pack(
            fill="x", pady=4
        )

        tk.Label(
            body,
            text="Tip: admins are created by the Super Admin from the Users tab.",
            bg="#f2f4f7",
            fg="#555",
            font=("Arial", 8),
            wraplength=360,
            justify="left",
        ).pack(pady=(10, 0))

    def login(self):
        email = self.email.get().strip()
        password = self.password.get()
        if not email or not password:
            messagebox.showerror("Error", "Enter email and password")
            return
        hashed = hash_password(password)
        cursor.execute(
            """
            SELECT id, role_id, name FROM users
            WHERE email=%s AND password=%s AND deleted_at IS NULL
            """,
            (email, hashed),
        )
        user = cursor.fetchone()
        if user:
            user_id, role_id, name = user
            set_user(user_id, role_id, name)
            log_login_attempt(user_id, email, "SUCCESS")
            messagebox.showinfo("Success", f"Welcome, {name}!")
            self.root.destroy()
            import main_window
            root = tk.Tk()
            main_window.MainWindow(root)
            root.mainloop()
        else:
            log_login_attempt(None, email, "FAILED")
            messagebox.showerror("Error", "Invalid email or password")

    def open_register(self):
        RegisterDialog(self.root)


class RegisterDialog(tk.Toplevel):
    """User-only self-registration dialog (admins/superadmin are never created here)."""

    def __init__(self, parent):
        super().__init__(parent)
        self.title("Create Account")
        self.geometry("440x560")
        self.configure(bg="#f2f4f7")
        self.resizable(False, False)

        tk.Label(
            self,
            text="New User Account",
            bg="#f2f4f7",
            font=("Arial", 14, "bold"),
        ).pack(pady=(15, 10))

        form = tk.Frame(self, bg="#f2f4f7")
        form.pack(fill="both", expand=True, padx=25)

        def row(label):
            tk.Label(form, text=label, bg="#f2f4f7", anchor="w").pack(fill="x")
            e = tk.Entry(form)
            e.pack(fill="x", pady=(0, 6))
            return e

        self.e_first = row("First name *")
        self.e_last = row("Last name *")
        self.e_phone = row("Phone *")
        self.e_address = row("Address *")
        self.e_email = row("Email *")

        tk.Label(form, text="Password *", bg="#f2f4f7", anchor="w").pack(fill="x")
        self.e_pw = tk.Entry(form, show="*")
        self.e_pw.pack(fill="x", pady=(0, 2))
        self.e_pw.bind("<KeyRelease>", self._update_strength)

        self.lbl_strength = tk.Label(
            form, text="Strength: —", bg="#f2f4f7", anchor="w", font=("Arial", 9)
        )
        self.lbl_strength.pack(fill="x", pady=(0, 6))

        tk.Label(form, text="Confirm password *", bg="#f2f4f7", anchor="w").pack(fill="x")
        self.e_pw2 = tk.Entry(form, show="*")
        self.e_pw2.pack(fill="x", pady=(0, 10))

        self.var_terms = tk.IntVar()
        terms_frame = tk.Frame(form, bg="#f2f4f7")
        terms_frame.pack(fill="x", pady=(0, 5))
        tk.Checkbutton(
            terms_frame,
            text="I accept the ",
            variable=self.var_terms,
            bg="#f2f4f7",
        ).pack(side=tk.LEFT)
        link = tk.Label(
            terms_frame,
            text="Terms & Conditions",
            fg="#1e3a8a",
            cursor="hand2",
            bg="#f2f4f7",
        )
        link.pack(side=tk.LEFT)
        link.bind("<Button-1>", lambda *_: messagebox.showinfo("Terms & Conditions", TERMS_TEXT))

        tk.Button(
            self,
            text="Register",
            bg="#1e3a8a",
            fg="white",
            font=("Arial", 11, "bold"),
            command=self.submit,
        ).pack(pady=15, fill="x", padx=25)

    def _update_strength(self, *_):
        score, label, colour = password_strength(self.e_pw.get())
        self.lbl_strength.config(text=f"Strength: {label}", fg=colour)

    def submit(self):
        first = self.e_first.get().strip()
        last = self.e_last.get().strip()
        phone = self.e_phone.get().strip()
        addr = self.e_address.get().strip()
        email = self.e_email.get().strip()
        pw = self.e_pw.get()
        pw2 = self.e_pw2.get()

        if not all([first, last, phone, addr, email, pw]):
            messagebox.showerror("Error", "All fields marked * are required")
            return
        if "@" not in email or "." not in email:
            messagebox.showerror("Error", "Enter a valid email address")
            return
        if pw != pw2:
            messagebox.showerror("Error", "Passwords don't match")
            return
        score, _, _ = password_strength(pw)
        if score < 3:
            messagebox.showerror(
                "Weak password",
                "Password must be at least 'Fair' strength — mix upper, lower, "
                "digit and a symbol, min 8 characters.",
            )
            return
        if not self.var_terms.get():
            messagebox.showerror("Error", "You must accept the Terms & Conditions")
            return

        cursor.execute("SELECT 1 FROM users WHERE email=%s", (email,))
        if cursor.fetchone():
            messagebox.showerror("Error", "Email already registered")
            return

        full_name = f"{first} {last}".strip()
        # ALL self-registrations are role_id = 1 (user). Admins are created by
        # the superadmin from the Users tab; there is only ever one superadmin.
        cursor.execute(
            """
            INSERT INTO users (name, first_name, last_name, phone, address,
                               email, password, role_id, accepted_terms)
            VALUES (%s, %s, %s, %s, %s, %s, %s, 1, 1)
            """,
            (full_name, first, last, phone, addr, email, hash_password(pw)),
        )
        conn.commit()
        messagebox.showinfo(
            "Success", "Account created. You can log in now as a standard user."
        )
        self.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    LoginApp(root)
    root.mainloop()
