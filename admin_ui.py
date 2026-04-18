import csv
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

from audit import log_action
from database import cursor, conn, DEFAULT_VIDEO_PATH, DEFAULT_CATEGORIES
from session import get_user


class AdminUI:
    """Admin tab: create/edit trainings, manage (multiple-choice) pause questions,
    export analytics, browse categories, etc."""

    def __init__(self, parent_frame):
        self.admin_user_id = get_user()["user_id"]

        self.outer = tk.Frame(parent_frame)
        self.outer.pack(fill=tk.BOTH, expand=True)

        # Sub-notebook inside the admin area
        nb = ttk.Notebook(self.outer)
        nb.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.training_frame = tk.Frame(nb, bg="#f9fafb")
        nb.add(self.training_frame, text="Trainings & Questions")

        self.analytics_frame = tk.Frame(nb, bg="#f9fafb")
        nb.add(self.analytics_frame, text="Analytics")

        self._build_training_tab()
        self._build_analytics_tab()

    # ==========================================================
    # Trainings & Questions
    # ==========================================================
    def _build_training_tab(self):
        parent = self.training_frame

        # Left column: categories collapse menu
        left = tk.Frame(parent, bg="#eef2f7", width=220)
        left.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))
        left.pack_propagate(False)

        tk.Label(
            left,
            text="Categories",
            bg="#eef2f7",
            font=("Arial", 12, "bold"),
            fg="#1e3a8a",
        ).pack(pady=(10, 5))

        self.category_tree = ttk.Treeview(left, show="tree", height=18)
        self.category_tree.pack(fill="both", expand=True, padx=10, pady=5)
        self.category_tree.bind("<<TreeviewSelect>>", self._on_category_selected)

        # Right column: form + existing trainings
        right = tk.Frame(parent, bg="#f9fafb")
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # === Form ===
        form = tk.LabelFrame(right, text="Add / Edit Training", bg="#f9fafb", padx=10, pady=10)
        form.pack(fill="x", padx=10, pady=(0, 10))

        tk.Label(form, text="Title:", bg="#f9fafb").grid(row=0, column=0, sticky="w")
        self.entry_title = tk.Entry(form, width=45)
        self.entry_title.grid(row=0, column=1, columnspan=3, sticky="we", padx=5, pady=2)

        tk.Label(form, text="Category:", bg="#f9fafb").grid(row=1, column=0, sticky="w")
        self.cmb_category = ttk.Combobox(form, values=DEFAULT_CATEGORIES, width=30)
        self.cmb_category.grid(row=1, column=1, sticky="we", padx=5, pady=2)

        tk.Label(form, text="Video:", bg="#f9fafb").grid(row=2, column=0, sticky="w")
        self.entry_video = tk.Entry(form, width=38)
        self.entry_video.insert(0, DEFAULT_VIDEO_PATH)  # default video path
        self.entry_video.grid(row=2, column=1, sticky="we", padx=5, pady=2)
        tk.Button(form, text="Browse", command=self.browse_video).grid(row=2, column=2, padx=2)
        tk.Button(
            form,
            text="Use default",
            command=lambda: (self.entry_video.delete(0, tk.END),
                             self.entry_video.insert(0, DEFAULT_VIDEO_PATH)),
        ).grid(row=2, column=3, padx=2)

        form.grid_columnconfigure(1, weight=1)

        # === Pause questions editor ===
        q_frame = tk.LabelFrame(
            right, text="Pause Questions (Multiple Choice)", bg="#f9fafb", padx=10, pady=10
        )
        q_frame.pack(fill="x", padx=10, pady=(0, 10))

        header = tk.Frame(q_frame, bg="#f9fafb")
        header.pack(fill="x")
        tk.Label(
            header,
            text="Time (s) | Question | A / B / C / D | Correct",
            bg="#f9fafb",
            fg="#555",
            font=("Arial", 9, "italic"),
        ).pack(side=tk.LEFT)
        tk.Button(header, text="+ Add pause", bg="#2e7d32", fg="white",
                  command=self.add_pause_entry).pack(side=tk.RIGHT)

        self.pause_list_frame = tk.Frame(q_frame, bg="#f9fafb")
        self.pause_list_frame.pack(fill="x", pady=5)

        self.pause_entries = []  # list of dicts

        tk.Label(
            q_frame,
            text="Times are in seconds. Each pause holds the video for 10s while the trainee answers.",
            bg="#f9fafb",
            fg="#555",
            font=("Arial", 8),
        ).pack(anchor="w")

        self.lbl_overlap = tk.Label(q_frame, text="", bg="#f9fafb", fg="#b00020")
        self.lbl_overlap.pack(anchor="w")

        btns = tk.Frame(right, bg="#f9fafb")
        btns.pack(fill="x", padx=10, pady=5)
        tk.Button(
            btns,
            text="Save Training",
            bg="#1e3a8a",
            fg="white",
            font=("Arial", 11, "bold"),
            command=self.save_training,
        ).pack(side=tk.LEFT, padx=5)
        tk.Button(btns, text="Refresh", command=self._refresh_all).pack(side=tk.LEFT, padx=5)

        # === Existing trainings list ===
        list_frame = tk.LabelFrame(right, text="Existing Trainings", bg="#f9fafb", padx=10, pady=10)
        list_frame.pack(fill="both", expand=True, padx=10, pady=5)

        cols = ("ID", "Title", "Category", "Status")
        self.tv_trainings = ttk.Treeview(list_frame, columns=cols, show="headings", height=8)
        for c in cols:
            self.tv_trainings.heading(c, text=c)
            self.tv_trainings.column(c, width=120)
        self.tv_trainings.pack(fill="both", expand=True, side=tk.LEFT)

        tbtn = tk.Frame(list_frame, bg="#f9fafb")
        tbtn.pack(side=tk.RIGHT, fill=tk.Y, padx=5)
        tk.Button(tbtn, text="View Questions", command=self._view_questions).pack(fill="x", pady=2)
        tk.Button(tbtn, text="Delete", bg="#b00020", fg="white",
                  command=self._delete_training).pack(fill="x", pady=2)

        self._refresh_all()

    def _refresh_all(self):
        self._load_categories()
        self._load_trainings()

    def _load_categories(self):
        for i in self.category_tree.get_children():
            self.category_tree.delete(i)

        # Root ALL
        self.category_tree.insert("", "end", iid="__all__", text="All Categories", open=True)

        cursor.execute(
            "SELECT DISTINCT category FROM trainings WHERE deleted_at IS NULL"
        )
        used = {r[0] for r in cursor.fetchall() if r[0]}
        for cat in sorted(set(DEFAULT_CATEGORIES) | used):
            self.category_tree.insert("__all__", "end", iid=f"cat::{cat}", text=cat)

    def _on_category_selected(self, _evt):
        sel = self.category_tree.selection()
        if not sel:
            return
        iid = sel[0]
        if iid.startswith("cat::"):
            self._load_trainings(filter_category=iid.split("::", 1)[1])
        else:
            self._load_trainings()

    def _load_trainings(self, filter_category=None):
        for i in self.tv_trainings.get_children():
            self.tv_trainings.delete(i)
        q = "SELECT id, title, category, status FROM trainings WHERE deleted_at IS NULL"
        params = []
        if filter_category:
            q += " AND category=%s"
            params.append(filter_category)
        q += " ORDER BY created_at DESC"
        cursor.execute(q, params)
        for row in cursor.fetchall():
            self.tv_trainings.insert("", "end", values=row)

    # ---------- Form handlers ----------
    def browse_video(self):
        file_path = filedialog.askopenfilename(filetypes=[("MP4", "*.mp4"), ("All", "*.*")])
        if file_path:
            self.entry_video.delete(0, tk.END)
            self.entry_video.insert(0, file_path)

    def add_pause_entry(self, existing=None):
        row = tk.Frame(self.pause_list_frame, bg="#f9fafb", pady=2)
        row.pack(fill="x")

        tk.Label(row, text="⏱", bg="#f9fafb").pack(side=tk.LEFT)
        e_time = tk.Entry(row, width=5)
        e_time.pack(side=tk.LEFT)
        lbl_ind = tk.Label(row, text="at 10s", bg="#f9fafb", fg="#555", font=("Arial", 8))
        lbl_ind.pack(side=tk.LEFT, padx=(2, 5))

        def update_indicator(*_):
            try:
                sec = int(e_time.get() or 0)
                mm, ss = divmod(sec, 60)
                lbl_ind.config(text=f"at {mm:02d}:{ss:02d}")
            except ValueError:
                lbl_ind.config(text="?")
            self._check_overlaps()

        e_time.bind("<KeyRelease>", update_indicator)

        e_q = tk.Entry(row, width=30)
        e_q.pack(side=tk.LEFT, padx=2, fill="x", expand=True)

        e_a = tk.Entry(row, width=10); e_a.pack(side=tk.LEFT, padx=1)
        e_b = tk.Entry(row, width=10); e_b.pack(side=tk.LEFT, padx=1)
        e_c = tk.Entry(row, width=10); e_c.pack(side=tk.LEFT, padx=1)
        e_d = tk.Entry(row, width=10); e_d.pack(side=tk.LEFT, padx=1)

        cmb_correct = ttk.Combobox(row, values=["A", "B", "C", "D"], width=3)
        cmb_correct.pack(side=tk.LEFT, padx=2)

        entry = dict(row=row, time=e_time, q=e_q, a=e_a, b=e_b, c=e_c, d=e_d, correct=cmb_correct)

        def remove():
            if messagebox.askyesno("Confirm", "Remove this pause question?"):
                row.destroy()
                if entry in self.pause_entries:
                    self.pause_entries.remove(entry)
                self._check_overlaps()

        tk.Button(row, text="X", fg="white", bg="#b00020", command=remove).pack(side=tk.LEFT, padx=2)

        # Pre-populate when editing
        if existing:
            e_time.insert(0, str(existing.get("pause_time", 10)))
            e_q.insert(0, existing.get("question", "") or "")
            e_a.insert(0, existing.get("choice_a", "") or "")
            e_b.insert(0, existing.get("choice_b", "") or "")
            e_c.insert(0, existing.get("choice_c", "") or "")
            e_d.insert(0, existing.get("choice_d", "") or "")
            cmb_correct.set(existing.get("correct_choice", "") or "")
        else:
            e_time.insert(0, "10")
        update_indicator()

        self.pause_entries.append(entry)
        self._check_overlaps()

    def _check_overlaps(self):
        """Warn when two pauses are within the 10s window of each other."""
        times = []
        for e in self.pause_entries:
            try:
                times.append(int(e["time"].get()))
            except ValueError:
                pass
        times.sort()
        for a, b in zip(times, times[1:]):
            if b - a < 10:
                self.lbl_overlap.config(
                    text=f"⚠ Overlap: pauses at {a}s and {b}s are less than 10s apart"
                )
                return
        self.lbl_overlap.config(text="")

    def save_training(self):
        title = self.entry_title.get().strip()
        category = (self.cmb_category.get() or "").strip() or "General"
        video_path = self.entry_video.get().strip() or DEFAULT_VIDEO_PATH

        if not title:
            messagebox.showerror("Error", "Training title is required")
            return

        cursor.execute(
            """
            INSERT INTO trainings (title, category, media_path, created_by, updated_by, status)
            VALUES (%s, %s, %s, %s, %s, 'active')
            """,
            (title, category, video_path, self.admin_user_id, self.admin_user_id),
        )
        conn.commit()
        training_id = cursor.lastrowid
        log_action(
            self.admin_user_id, "trainings", training_id, "INSERT",
            new_value=f"{title} / {category}",
        )

        saved = 0
        for e in self.pause_entries:
            try:
                pause_time = int(e["time"].get())
            except ValueError:
                continue
            q = e["q"].get().strip()
            if not q:
                continue
            a, b, c, d = (e["a"].get().strip(), e["b"].get().strip(),
                          e["c"].get().strip(), e["d"].get().strip())
            correct = (e["correct"].get() or "").upper() or None
            q_type = "mcq" if any([a, b, c, d]) else "open"
            if q_type == "mcq" and correct not in {"A", "B", "C", "D"}:
                messagebox.showerror(
                    "Error",
                    f"Question at {pause_time}s is multiple choice but the correct answer is not set (A/B/C/D).",
                )
                continue
            cursor.execute(
                """
                INSERT INTO pause_questions
                    (training_id, pause_time, pause_duration, question, question_type,
                     choice_a, choice_b, choice_c, choice_d, correct_choice,
                     created_by, updated_by)
                VALUES (%s, %s, 10, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (training_id, pause_time, q, q_type, a or None, b or None,
                 c or None, d or None, correct, self.admin_user_id, self.admin_user_id),
            )
            saved += 1
        conn.commit()

        messagebox.showinfo("Success", f"Training saved with {saved} question(s).")
        self.entry_title.delete(0, tk.END)
        self.cmb_category.set("")
        self.entry_video.delete(0, tk.END)
        self.entry_video.insert(0, DEFAULT_VIDEO_PATH)
        for e in self.pause_entries:
            e["row"].destroy()
        self.pause_entries.clear()
        self._refresh_all()

    def _view_questions(self):
        sel = self.tv_trainings.selection()
        if not sel:
            messagebox.showerror("Error", "Select a training first")
            return
        tid = self.tv_trainings.item(sel[0])["values"][0]
        QuestionManagerDialog(self.outer, tid, self.admin_user_id,
                              on_change=self._refresh_all)

    def _delete_training(self):
        sel = self.tv_trainings.selection()
        if not sel:
            messagebox.showerror("Error", "Select a training first")
            return
        tid = self.tv_trainings.item(sel[0])["values"][0]
        title = self.tv_trainings.item(sel[0])["values"][1]
        if not messagebox.askyesno("Confirm delete", f"Delete training '{title}'?"):
            return
        cursor.execute(
            "UPDATE trainings SET deleted_at=%s, updated_by=%s WHERE id=%s",
            (datetime.now(), self.admin_user_id, tid),
        )
        conn.commit()
        log_action(self.admin_user_id, "trainings", tid, "DELETE")
        self._refresh_all()

    # ==========================================================
    # Analytics tab
    # ==========================================================
    def _build_analytics_tab(self):
        parent = self.analytics_frame

        top = tk.Frame(parent, bg="#f9fafb")
        top.pack(fill="x", padx=10, pady=8)
        tk.Label(top, text="Trainee answers & scores", bg="#f9fafb",
                 font=("Arial", 12, "bold")).pack(side=tk.LEFT)
        tk.Button(top, text="Refresh", command=self._load_analytics).pack(side=tk.RIGHT, padx=4)
        tk.Button(
            top,
            text="Export CSV",
            bg="#1e3a8a",
            fg="white",
            command=self._export_analytics_csv,
        ).pack(side=tk.RIGHT, padx=4)

        cols = ("User", "Training", "Pause (s)", "Question", "Answer", "Correct?", "When")
        self.tv_analytics = ttk.Treeview(parent, columns=cols, show="headings", height=18)
        for c in cols:
            self.tv_analytics.heading(c, text=c)
            self.tv_analytics.column(c, width=130)
        self.tv_analytics.pack(fill="both", expand=True, padx=10, pady=10)

        self._load_analytics()

    def _load_analytics(self):
        for i in self.tv_analytics.get_children():
            self.tv_analytics.delete(i)
        cursor.execute(
            """
            SELECT u.name, t.title, ta.pause_time, ta.question, ta.answer,
                   ta.is_correct, ta.created_at
            FROM trainee_answers ta
            LEFT JOIN users u ON u.id = ta.user_id
            LEFT JOIN trainings t ON t.id = ta.training_id
            ORDER BY ta.created_at DESC
            LIMIT 2000
            """
        )
        for row in cursor.fetchall():
            correct = "—" if row[5] is None else ("✔" if row[5] else "✘")
            self.tv_analytics.insert("", "end",
                                     values=(row[0], row[1], row[2], row[3], row[4], correct, row[6]))

    def _export_analytics_csv(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV", "*.csv")]
        )
        if not path:
            return
        cursor.execute(
            """
            SELECT u.name, u.email, t.title, t.category, ta.pause_time,
                   ta.question, ta.answer, ta.is_correct, ta.created_at
            FROM trainee_answers ta
            LEFT JOIN users u ON u.id = ta.user_id
            LEFT JOIN trainings t ON t.id = ta.training_id
            ORDER BY ta.created_at DESC
            """
        )
        rows = cursor.fetchall()
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["User", "Email", "Training", "Category", "Pause (s)",
                        "Question", "Answer", "Correct", "When"])
            for r in rows:
                w.writerow(r)
        log_action(self.admin_user_id, "trainee_answers", 0, "EXPORT_CSV",
                   new_value=path)
        messagebox.showinfo("Exported", f"Saved {len(rows)} rows to {path}")


class QuestionManagerDialog(tk.Toplevel):
    """Manage existing pause questions for a specific training."""

    def __init__(self, parent, training_id, admin_user_id, on_change=None):
        super().__init__(parent)
        self.title(f"Questions for Training #{training_id}")
        self.geometry("760x450")
        self.training_id = training_id
        self.admin_user_id = admin_user_id
        self.on_change = on_change

        cols = ("ID", "Time", "Type", "Question", "Correct")
        self.tv = ttk.Treeview(self, columns=cols, show="headings", height=14)
        for c in cols:
            self.tv.heading(c, text=c)
            self.tv.column(c, width=130)
        self.tv.pack(fill="both", expand=True, padx=10, pady=10)

        btns = tk.Frame(self)
        btns.pack(fill="x", pady=5)
        tk.Button(btns, text="Delete", bg="#b00020", fg="white",
                  command=self.delete_q).pack(side=tk.LEFT, padx=5)
        tk.Button(btns, text="Close", command=self.destroy).pack(side=tk.RIGHT, padx=5)

        self.load()

    def load(self):
        for i in self.tv.get_children():
            self.tv.delete(i)
        cursor.execute(
            """
            SELECT id, pause_time, question_type, question, correct_choice
            FROM pause_questions
            WHERE training_id=%s AND deleted_at IS NULL
            ORDER BY pause_time
            """,
            (self.training_id,),
        )
        for row in cursor.fetchall():
            self.tv.insert("", "end", values=row)

    def delete_q(self):
        sel = self.tv.selection()
        if not sel:
            return
        qid = self.tv.item(sel[0])["values"][0]
        if not messagebox.askyesno("Confirm", "Delete this question?"):
            return
        cursor.execute(
            "UPDATE pause_questions SET deleted_at=%s, updated_by=%s WHERE id=%s",
            (datetime.now(), self.admin_user_id, qid),
        )
        conn.commit()
        log_action(self.admin_user_id, "pause_questions", qid, "DELETE")
        self.load()
        if self.on_change:
            self.on_change()
