import tkinter as tk
from tkinter import filedialog, messagebox
from database import cursor, conn
from datetime import datetime

class AdminUI:
    def __init__(self, root, admin_user_id=1):
        self.root = root
        self.root.title("Admin - Add Training")
        self.root.geometry("650x600")
        self.admin_user_id = admin_user_id

        tk.Label(root, text="Training Title:").pack()
        self.entry_title = tk.Entry(root, width=50)
        self.entry_title.pack()

        tk.Label(root, text="Category:").pack()
        self.entry_category = tk.Entry(root, width=50)
        self.entry_category.pack()

        tk.Label(root, text="Video Path:").pack()
        frame_video = tk.Frame(root)
        frame_video.pack()
        self.entry_video = tk.Entry(frame_video, width=40)
        self.entry_video.pack(side=tk.LEFT)
        tk.Button(frame_video, text="Browse", command=self.browse_video).pack(side=tk.LEFT)

        tk.Label(root, text="Add Pause Questions (seconds + question):").pack()
        self.frame_pauses = tk.Frame(root)
        self.frame_pauses.pack()

        self.pause_entries = []

        tk.Button(root, text="Add Pause Question", command=self.add_pause_entry).pack(pady=5)
        tk.Button(root, text="Save Training", command=self.save_training).pack(pady=10)

        tk.Label(root, text="Existing Questions:").pack()
        self.frame_existing = tk.Frame(root)
        self.frame_existing.pack()

        tk.Button(root, text="Refresh Questions", command=self.load_pause_questions).pack(pady=5)
        self.load_pause_questions()

    def browse_video(self):
        file_path = filedialog.askopenfilename(filetypes=[("MP4", "*.mp4"), ("All", "*.*")])
        if file_path:
            self.entry_video.delete(0, tk.END)
            self.entry_video.insert(0, file_path)

    def add_pause_entry(self):
        frame = tk.Frame(self.frame_pauses)
        frame.pack(pady=2)

        entry_time = tk.Entry(frame, width=10)
        entry_time.pack(side=tk.LEFT)
        entry_time.insert(0, "10")

        entry_question = tk.Entry(frame, width=40)
        entry_question.pack(side=tk.LEFT)
        entry_question.insert(0, "Type question")

        self.pause_entries.append((entry_time, entry_question))

    def save_training(self):
        title = self.entry_title.get()
        category = self.entry_category.get()
        video_path = self.entry_video.get()

        if not title or not category or not video_path:
            messagebox.showerror("Error", "Fill all fields")
            return

        cursor.execute("""
            INSERT INTO trainings (title, category, media_path, created_by, created_at)
            VALUES (%s, %s, %s, %s, %s)
        """, (title, category, video_path, self.admin_user_id, datetime.now()))
        conn.commit()
        training_id = cursor.lastrowid

        for time_entry, question_entry in self.pause_entries:
            try:
                pause_time = int(time_entry.get())
                question_text = question_entry.get()
                if question_text.strip():
                    cursor.execute("""
                        INSERT INTO pause_questions (training_id, pause_time, question, created_by, created_at)
                        VALUES (%s, %s, %s, %s, %s)
                    """, (training_id, pause_time, question_text, self.admin_user_id, datetime.now()))
            except ValueError:
                continue
        conn.commit()
        messagebox.showinfo("Success", "Training saved!")
        self.load_pause_questions()

    def load_pause_questions(self):
        for widget in self.frame_existing.winfo_children():
            widget.destroy()

        cursor.execute("SELECT id, pause_time, question FROM pause_questions WHERE deleted_at IS NULL")
        data = cursor.fetchall()

        for q_id, pause_time, question in data:
            frame = tk.Frame(self.frame_existing)
            frame.pack(pady=2)

            tk.Label(frame, text=f"{pause_time}s").pack(side=tk.LEFT)
            tk.Label(frame, text=question, width=40, anchor="w").pack(side=tk.LEFT)

            tk.Button(frame, text="Delete", fg="red", 
                     command=lambda q=q_id: self.delete_question(q)).pack(side=tk.LEFT)

    def delete_question(self, q_id):
        cursor.execute("UPDATE pause_questions SET deleted_at=%s WHERE id=%s", (datetime.now(), q_id))
        conn.commit()
        messagebox.showinfo("Deleted", "Question removed")
        self.load_pause_questions()

if __name__ == "__main__":
    root = tk.Tk()
    AdminUI(root)
    root.mainloop()

