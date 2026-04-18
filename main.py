import tkinter as tk
from tkinter import messagebox
from database import init_db, seed_roles, cursor
from media_player import VideoPlayer

# INIT DATABASE
init_db()
seed_roles()


class MainApp:
    def __init__(self, root, user_id):
        self.root = root
        self.user_id = user_id

        self.root.title("Customer Service Training System")
        self.root.geometry("600x400")

        tk.Label(root, text="Available Trainings", font=("Arial", 14)).pack(pady=10)

        # LISTBOX
        self.listbox = tk.Listbox(root, width=50, height=10)
        self.listbox.pack(pady=10)

        # LOAD TRAININGS
        self.load_trainings()

        # START BUTTON
        tk.Button(root, text="Start Training", command=self.start_training).pack(pady=10)

    def load_trainings(self):
        self.listbox.delete(0, tk.END)

        cursor.execute("""
        SELECT id, title FROM trainings
        WHERE deleted_at IS NULL
        """)
        trainings = cursor.fetchall()

        self.training_data = trainings

        for t in trainings:
            self.listbox.insert(tk.END, t[1])

    def start_training(self):
        selected = self.listbox.curselection()

        if not selected:
            messagebox.showerror("Error", "Please select a training")
            return

        index = selected[0]
        training_id = self.training_data[index][0]

        cursor.execute("""
        SELECT media_path FROM trainings WHERE id=?
        """, (training_id,))
        result = cursor.fetchone()

        if not result:
            messagebox.showerror("Error", "Video not found")
            return

        video_path = result[0]

        # OPEN VIDEO PLAYER
        new_window = tk.Toplevel(self.root)
        new_window.title("Training Player")
        new_window.geometry("820x600")

        VideoPlayer(new_window, video_path, training_id, self.user_id)


# RUN (TEMP TEST USER)
if __name__ == "__main__":
    root = tk.Tk()

    # TEMP USER ID (replace later with login system)
    user_id = 1

    app = MainApp(root, user_id)
    root.mainloop()