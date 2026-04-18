import tkinter as tk
from tkinter import messagebox
from database import cursor
from media_player import VideoPlayer
from session import get_user

class TraineeUI:
    def __init__(self, parent_frame):
        self.frame = tk.Frame(parent_frame)
        self.frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

        self.user_id = get_user()['user_id']

        tk.Label(self.frame, text="Available Trainings", font=("Arial", 14)).pack(pady=10)

        list_frame = tk.Frame(self.frame)
        list_frame.pack(pady=10)
        self.listbox = tk.Listbox(list_frame, width=50, height=12)
        scrollbar = tk.Scrollbar(list_frame)
        self.listbox.config(yscrollcommand=scrollbar.set)
        scrollbar.config(command=self.listbox.yview)
        self.listbox.pack(side=tk.LEFT, fill=tk.BOTH)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        user = get_user()
        if user['role_id'] == 3:  # superadmin only
            tk.Button(self.frame, text="Delete Training", command=self.delete_training, fg="red", bg="pink").pack(side=tk.LEFT)
        tk.Button(self.frame, text="Start Training", command=self.start_training, font=("Arial", 12)).pack(side=tk.LEFT, padx=10)

        self.training_data = []
        self.load_trainings()

    def load_trainings(self):
        self.listbox.delete(0, tk.END)

        cursor.execute("""
            SELECT id, title FROM trainings 
            WHERE deleted_at IS NULL OR deleted_at = '0000-00-00 00:00:00'
        """)
        trainings = cursor.fetchall()
        self.training_data = trainings

        for t in trainings:
            self.listbox.insert(tk.END, t[1])

    def delete_training(self):
        from datetime import datetime
        from database import conn
        from audit import log_action
        selected = self.listbox.curselection()
        if not selected:
            messagebox.showerror("Error", "Please select a training")
            return
        if not messagebox.askyesno("Confirm", "Delete this training?"):
            return
        index = selected[0]
        training_id = self.training_data[index][0]
        cursor.execute("UPDATE trainings SET deleted_at=%s WHERE id=%s", (datetime.now(), training_id))
        conn.commit()
        log_action(get_user()['user_id'], 'trainings', training_id, 'DELETE')
        messagebox.showinfo("Deleted", "Training soft-deleted")
        self.load_trainings()

    def start_training(self):
        selected = self.listbox.curselection()
        if not selected:
            messagebox.showerror("Error", "Please select a training")
            return

        index = selected[0]
        training_id = self.training_data[index][0]

        cursor.execute("""
            SELECT media_path FROM trainings WHERE id=%s
        """, (training_id,))
        result = cursor.fetchone()
        if not result:
            messagebox.showerror("Error", "Video not found")
            return

        video_path = result[0]

        new_window = tk.Toplevel(self.frame)
        new_window.title("Training Player")
        new_window.geometry("900x650")
        VideoPlayer(new_window, video_path, training_id, self.user_id)

