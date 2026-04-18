import vlc
import tkinter as tk
from tkinter import simpledialog, messagebox
from database import cursor, conn
from datetime import datetime

class VideoPlayer:
    def __init__(self, root, video_path, training_id, user_id=None):
        self.root = root
        self.video_path = video_path
        self.training_id = training_id
        self.user_id = user_id or 1

        self.instance = vlc.Instance()
        self.player = self.instance.media_player_new()
        media = self.instance.media_new(video_path)
        self.player.set_media(media)

        self.video_frame = tk.Frame(root, width=800, height=450, bg="black")
        self.video_frame.pack(pady=20)
        self.video_frame.update()
        self.player.set_hwnd(self.video_frame.winfo_id())

        tk.Button(root, text="Play", command=self.play).pack(pady=10)

        cursor.execute("""
            SELECT pause_time, question FROM pause_questions 
            WHERE training_id=%s AND (deleted_at IS NULL OR deleted_at = '0000-00-00 00:00:00')
        """, (training_id,))
        self.pause_data = cursor.fetchall()

        self.asked = set()
        self.check_pauses()

    def play(self):
        self.player.play()

    def check_pauses(self):
        if self.player.is_playing():
            current_time = self.player.get_time() // 1000

            for pause_time, question in self.pause_data:
                if pause_time == current_time and pause_time not in self.asked:
                    self.player.pause()
                    self.asked.add(pause_time)
                    answer = simpledialog.askstring("Pause Question", question)
                    if answer:
                        cursor.execute("""
                            INSERT INTO trainee_answers 
                            (user_id, training_id, pause_time, question, answer, created_at) 
                            VALUES (%s, %s, %s, %s, %s, %s)
                        """, (self.user_id, self.training_id, pause_time, question, answer, datetime.now()))
                        conn.commit()
                        messagebox.showinfo("Saved", "Answer recorded!")
                    self.player.play()
        self.root.after(1000, self.check_pauses)

if __name__ == "__main__":
    root = tk.Tk()
    root.geometry("820x600")
    VideoPlayer(root, "assets/videos/sample.mp4", 1)
    root.mainloop()

