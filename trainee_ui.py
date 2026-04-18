import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk

from audit import log_action
from database import cursor, conn, DEFAULT_CATEGORIES
from media_player import VideoPlayer
from session import get_user


class TraineeUI:
    """The Trainings browser. Lists trainings, allows category filter + search,
    and starts the video player."""

    def __init__(self, parent_frame):
        self.frame = tk.Frame(parent_frame, bg="#f9fafb")
        self.frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

        user = get_user()
        self.user_id = user["user_id"]
        self.role_id = user["role_id"]

        tk.Label(
            self.frame,
            text="Available Trainings",
            bg="#f9fafb",
            font=("Arial", 16, "bold"),
            fg="#1e3a8a",
        ).pack(anchor="w", pady=(0, 10))

        # Filter bar
        filt = tk.Frame(self.frame, bg="#f9fafb")
        filt.pack(fill="x", pady=(0, 10))

        tk.Label(filt, text="Search:", bg="#f9fafb").pack(side=tk.LEFT)
        self.entry_search = tk.Entry(filt, width=25)
        self.entry_search.pack(side=tk.LEFT, padx=5)
        self.entry_search.bind("<KeyRelease>", lambda *_: self.load_trainings())

        tk.Label(filt, text="Category:", bg="#f9fafb").pack(side=tk.LEFT, padx=(15, 2))
        self.cmb_category = ttk.Combobox(
            filt, values=["All"] + list(DEFAULT_CATEGORIES), state="readonly", width=20
        )
        self.cmb_category.current(0)
        self.cmb_category.pack(side=tk.LEFT)
        self.cmb_category.bind("<<ComboboxSelected>>", lambda *_: self.load_trainings())

        tk.Button(filt, text="Refresh", command=self.load_trainings).pack(side=tk.RIGHT)

        # Table
        cols = ("ID", "Title", "Category", "Added")
        self.tree = ttk.Treeview(self.frame, columns=cols, show="headings", height=14)
        for c in cols:
            self.tree.heading(c, text=c, command=lambda cc=c: self._sort_by(cc, False))
            self.tree.column(c, width=150)
        self.tree.pack(fill=tk.BOTH, expand=True)

        # Action row
        actions = tk.Frame(self.frame, bg="#f9fafb")
        actions.pack(fill="x", pady=10)

        tk.Button(
            actions,
            text="▶ Start Training",
            bg="#1e3a8a",
            fg="white",
            font=("Arial", 11, "bold"),
            command=self.start_training,
        ).pack(side=tk.LEFT, padx=5)

        # Admins & Super-admins can delete from this browser
        if self.role_id >= 2:
            tk.Button(
                actions,
                text="Delete Training",
                bg="#b00020",
                fg="white",
                command=self.delete_training,
            ).pack(side=tk.LEFT, padx=5)

        self.load_trainings()

    def _sort_by(self, col, reverse):
        data = [(self.tree.set(k, col), k) for k in self.tree.get_children("")]
        try:
            data.sort(key=lambda t: int(t[0]), reverse=reverse)
        except ValueError:
            data.sort(key=lambda t: str(t[0]).lower(), reverse=reverse)
        for idx, (_, k) in enumerate(data):
            self.tree.move(k, "", idx)
        self.tree.heading(col, command=lambda: self._sort_by(col, not reverse))

    def load_trainings(self):
        for i in self.tree.get_children():
            self.tree.delete(i)

        q = """
            SELECT id, title, category, created_at FROM trainings
            WHERE deleted_at IS NULL
        """
        params = []

        cat = self.cmb_category.get()
        if cat and cat != "All":
            q += " AND category=%s"
            params.append(cat)

        search = self.entry_search.get().strip()
        if search:
            q += " AND (title LIKE %s OR category LIKE %s)"
            s = f"%{search}%"
            params.extend([s, s])

        q += " ORDER BY created_at DESC"
        cursor.execute(q, params)

        for row in cursor.fetchall():
            self.tree.insert("", "end", values=row)

    def _selected_training(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showerror("Error", "Please select a training")
            return None
        vals = self.tree.item(sel[0])["values"]
        return int(vals[0])

    def start_training(self):
        tid = self._selected_training()
        if tid is None:
            return

        cursor.execute("SELECT media_path, title FROM trainings WHERE id=%s", (tid,))
        row = cursor.fetchone()
        if not row:
            messagebox.showerror("Error", "Training not found")
            return
        video_path, title = row

        win = tk.Toplevel(self.frame)
        win.title(f"Training: {title}")
        win.geometry("1000x700")
        VideoPlayer(win, video_path, tid, self.user_id)

    def delete_training(self):
        tid = self._selected_training()
        if tid is None:
            return
        if not messagebox.askyesno("Confirm", "Delete this training?"):
            return
        cursor.execute(
            "UPDATE trainings SET deleted_at=%s, updated_by=%s WHERE id=%s",
            (datetime.now(), self.user_id, tid),
        )
        conn.commit()
        log_action(self.user_id, "trainings", tid, "DELETE")
        messagebox.showinfo("Deleted", "Training deleted")
        self.load_trainings()
