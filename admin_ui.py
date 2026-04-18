import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from database import cursor, conn
from datetime import datetime
from session import get_user
from audit import log_action

class AdminUI:
    def __init__(self, parent_frame):
        self.frame = tk.Frame(parent_frame)
        self.frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

        self.admin_user_id = get_user()['user_id']

        tk.Label(self.frame, text="Training Title:", font=("Arial", 12)).pack(anchor="w")
        self.entry_title = tk.Entry(self.frame, width=50)
        self.entry_title.pack(fill="x", pady=(0,10))

        tk.Label(self.frame, text="Category:", font=("Arial", 12)).pack(anchor="w")
        self.entry_category = tk.Entry(self.frame, width=50)
        self.entry_category.pack(fill="x", pady=(0,10))

        tk.Label(self.frame, text="Video Path:", font=("Arial", 12)).pack(anchor="w")
        frame_video = tk.Frame(self.frame)
        frame_video.pack(fill="x", pady=(0,10))
        self.entry_video = tk.Entry(frame_video, width=40)
        self.entry_video.pack(side=tk.LEFT, fill="x", expand=True)
        tk.Button(frame_video, text="Browse", command=self.browse_video).pack(side=tk.RIGHT)

        tk.Label(self.frame, text="Pause Questions:", font=("Arial", 12)).pack(anchor="w", pady=(20,5))
        self.frame_pauses = tk.Frame(self.frame)
        self.frame_pauses.pack(fill="x", pady=(0,10))

        self.pause_entries = []
        tk.Button(self.frame, text="Add Pause", bg="lightgreen", command=self.add_pause_entry).pack(pady=5)
        tk.Button(self.frame, text="Save Training", bg="lightblue", font=("Arial", 12, "bold"), command=self.save_training).pack(pady=10)

        tk.Label(self.frame, text="Existing Questions:", font=("Arial", 12)).pack(anchor="w", pady=(20,5))
        self.frame_existing = tk.Frame(self.frame)
        self.frame_existing.pack(fill="both", expand=True, pady=(0,10))

        tk.Button(self.frame, text="Refresh", command=self.load_pause_questions).pack()

        self.load_pause_questions()

    def browse_video(self):
        file_path = filedialog.askopenfilename(filetypes=[("MP4", "*.mp4")])
        if file_path:
            self.entry_video.delete(0, tk.END)
            self.entry_video.insert(0, file_path)

    def add_pause_entry(self):
        frame = tk.Frame(self.frame_pauses)
        frame.pack(fill="x", pady=2)

        entry_time = tk.Entry(frame, width=10)
        entry_time.pack(side=tk.LEFT)
        entry_time.insert(0, "10")

        entry_question = tk.Entry(frame, width=50)
        entry_question.pack(side=tk.LEFT, fill="x", expand=True, padx=(10,0))

        tk.Button(frame, text="X", command=frame.destroy).pack(side=tk.RIGHT)

        self.pause_entries.append((entry_time, entry_question))

    def save_training(self):
        title = self.entry_title.get().strip()
        category = self.entry_category.get().strip()
        video_path = self.entry_video.get().strip()

        if not title or not category or not video_path:
            messagebox.showerror("Error", "Fill all fields")
            return

        cursor.execute("""
            INSERT INTO trainings (title, category, media_path, created_by) VALUES (%s, %s, %s, %s)
        """, (title, category, video_path, self.admin_user_id))
        conn.commit()
        training_id = cursor.lastrowid
        log_action(self.admin_user_id, 'trainings', training_id, 'CREATE')

        for time_entry, question_entry in self.pause_entries:
            try:
                pause_time = int(time_entry.get())
                question_text = question_entry.get().strip()
                if question_text:
                    cursor.execute("""
                        INSERT INTO pause_questions (training_id, pause_time, question, created_by) 
                        VALUES (%s, %s, %s, %s)
                    """, (training_id, pause_time, question_text, self.admin_user_id))
            except ValueError:
                pass
        conn.commit()
        messagebox.showinfo("Success", "Training saved!")
        self.entry_title.delete(0, tk.END)
        self.entry_category.delete(0, tk.END)
        self.entry_video.delete(0, tk.END)
        self.pause_entries.clear()
        for widget in self.frame_pauses.winfo_children():
            widget.destroy()
        self.load_pause_questions()

    def load_pause_questions(self):
        for widget in self.frame_existing.winfo_children():
            widget.destroy()

        cursor.execute("SELECT id, pause_time, question FROM pause_questions WHERE deleted_at IS NULL")
        data = cursor.fetchall()

        for q_id, pause_time, question in data:
            frame = tk.Frame(self.frame_existing, relief="ridge", bd=1)
            frame.pack(fill="x", pady=2)

            tk.Label(frame, text=f"{pause_time}s:").pack(side=tk.LEFT, padx=5)
            tk.Label(frame, text=question[:80]+"..." if len(question)>80 else question).pack(side=tk.LEFT, padx=5)
            tk.Button(frame, text="Delete", fg="red", command=lambda q=q_id: self.delete_question(q)).pack(side=tk.RIGHT, padx=5)

    def delete_question(self, q_id):
        if messagebox.askyesno("Confirm", "Delete question?"):
            cursor.execute("UPDATE pause_questions SET deleted_at=%s WHERE id=%s", (datetime.now(), q_id))
            conn.commit()
            log_action(self.admin_user_id, 'pause_questions', q_id, 'DELETE')
            self.load_pause_questions()

