import sys
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, simpledialog, ttk

from database import cursor, conn


try:
    import vlc  # python-vlc
    VLC_AVAILABLE = True
except Exception as e:
    print(f"python-vlc not available: {e}")
    vlc = None
    VLC_AVAILABLE = False


class VideoPlayer:
    """Training video player with:
    - play / pause
    - volume slider
    - maximize / minimize (toggle fullscreen)
    - pause questions (open-ended OR multiple choice with auto-grading)
    """

    PAUSE_DURATION_MS = 10_000  # 10 second quiz window per question (enforced by UI)

    def __init__(self, root, video_path, training_id, user_id=None):
        self.root = root
        self.video_path = video_path
        self.training_id = training_id
        self.user_id = user_id or 1
        self._is_fullscreen = False

        self._build_ui()

        # Load all pause questions for this training
        cursor.execute(
            """
            SELECT pause_time, question, question_type, choice_a, choice_b,
                   choice_c, choice_d, correct_choice
            FROM pause_questions
            WHERE training_id=%s AND deleted_at IS NULL
            ORDER BY pause_time
            """,
            (training_id,),
        )
        self.pause_data = cursor.fetchall()
        self.asked = set()

        # Player
        self._setup_player()

        # Start polling loop
        self.root.after(500, self.check_pauses)

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------
    def _build_ui(self):
        self.container = tk.Frame(self.root, bg="black")
        self.container.pack(fill=tk.BOTH, expand=True)

        self.video_frame = tk.Frame(self.container, bg="black")
        self.video_frame.pack(fill=tk.BOTH, expand=True)

        controls = tk.Frame(self.container, bg="#1e3a8a", height=55)
        controls.pack(fill="x")

        self.btn_play = tk.Button(controls, text="▶ Play", width=8,
                                  command=self.toggle_play, bg="white")
        self.btn_play.pack(side=tk.LEFT, padx=8, pady=8)

        tk.Button(controls, text="⏸ Pause", width=8,
                  command=self.pause, bg="white").pack(side=tk.LEFT, padx=4)
        tk.Button(controls, text="⛶ Fullscreen", width=12,
                  command=self.toggle_fullscreen, bg="white").pack(side=tk.LEFT, padx=4)

        tk.Label(controls, text="Volume", fg="white", bg="#1e3a8a").pack(side=tk.LEFT, padx=(20, 2))
        self.vol_var = tk.IntVar(value=80)
        self.vol_slider = ttk.Scale(
            controls,
            from_=0,
            to=100,
            orient="horizontal",
            variable=self.vol_var,
            command=self._on_volume,
            length=150,
        )
        self.vol_slider.pack(side=tk.LEFT, padx=5)
        self.lbl_vol = tk.Label(controls, text="80%", fg="white", bg="#1e3a8a", width=5)
        self.lbl_vol.pack(side=tk.LEFT)

        self.lbl_time = tk.Label(controls, text="0:00 / 0:00",
                                 fg="white", bg="#1e3a8a")
        self.lbl_time.pack(side=tk.RIGHT, padx=15)

        tk.Button(controls, text="✕ Close", bg="#b00020", fg="white",
                  command=self._close).pack(side=tk.RIGHT, padx=8)

    # ------------------------------------------------------------------
    # VLC player setup
    # ------------------------------------------------------------------
    def _setup_player(self):
        if not VLC_AVAILABLE:
            tk.Label(
                self.video_frame,
                text=(
                    "python-vlc / libVLC is not available in this environment.\n"
                    "Quiz pauses will still work as a time-based demo."
                ),
                bg="black", fg="white", font=("Arial", 12), pady=80,
            ).pack(fill="both", expand=True)
            self.player = None
            self.instance = None
            self._start_time = datetime.now()
            return

        self.instance = vlc.Instance("--no-xlib")
        self.player = self.instance.media_player_new()
        try:
            media = self.instance.media_new(self.video_path)
            self.player.set_media(media)
        except Exception as e:
            print(f"Media load error: {e}")

        # Attach the video frame as the host window
        self.root.update_idletasks()
        hwnd = self.video_frame.winfo_id()
        try:
            if sys.platform.startswith("linux"):
                self.player.set_xwindow(hwnd)
            elif sys.platform == "win32":
                self.player.set_hwnd(hwnd)
            elif sys.platform == "darwin":
                self.player.set_nsobject(hwnd)
        except Exception as e:
            print(f"Attach window error: {e}")

        self._on_volume(self.vol_var.get())

    # ------------------------------------------------------------------
    # Controls
    # ------------------------------------------------------------------
    def toggle_play(self):
        if not self.player:
            return
        if self.player.is_playing():
            self.player.pause()
            self.btn_play.config(text="▶ Play")
        else:
            self.player.play()
            self.btn_play.config(text="⏸ Pause")

    def pause(self):
        if self.player and self.player.is_playing():
            self.player.pause()
            self.btn_play.config(text="▶ Play")

    def play(self):
        if self.player:
            self.player.play()
            self.btn_play.config(text="⏸ Pause")

    def _on_volume(self, val):
        try:
            v = int(float(val))
        except (ValueError, TypeError):
            v = 80
        self.lbl_vol.config(text=f"{v}%")
        if self.player:
            try:
                self.player.audio_set_volume(v)
            except Exception:
                pass

    def toggle_fullscreen(self):
        self._is_fullscreen = not self._is_fullscreen
        try:
            self.root.attributes("-fullscreen", self._is_fullscreen)
        except Exception:
            # fall back to zoomed state
            self.root.state("zoomed" if self._is_fullscreen else "normal")

    def _close(self):
        try:
            if self.player:
                self.player.stop()
        except Exception:
            pass
        self.root.destroy()

    # ------------------------------------------------------------------
    # Time / pauses
    # ------------------------------------------------------------------
    def _current_seconds(self):
        if self.player and VLC_AVAILABLE:
            try:
                return self.player.get_time() // 1000
            except Exception:
                return 0
        # fallback mode for no-VLC environment: seconds since open
        return int((datetime.now() - self._start_time).total_seconds())

    def _length_seconds(self):
        if self.player and VLC_AVAILABLE:
            try:
                return max(0, self.player.get_length() // 1000)
            except Exception:
                return 0
        return 0

    def check_pauses(self):
        try:
            current = self._current_seconds()
            length = self._length_seconds()
            mm, ss = divmod(max(0, current), 60)
            lm, ls = divmod(max(0, length), 60)
            self.lbl_time.config(text=f"{mm}:{ss:02d} / {lm}:{ls:02d}")

            for row in self.pause_data:
                pause_time, question, q_type, a, b, c, d, correct = row
                if current >= pause_time and pause_time not in self.asked:
                    self.asked.add(pause_time)
                    self.pause()
                    self._show_question(pause_time, question, q_type, a, b, c, d, correct)
                    break
        except Exception as e:
            print(f"pause-check error: {e}")
        # Keep polling
        try:
            self.root.after(500, self.check_pauses)
        except tk.TclError:
            pass

    def _show_question(self, pause_time, question, q_type, a, b, c, d, correct):
        dlg = PauseQuestionDialog(
            self.root,
            pause_time=pause_time,
            question=question,
            q_type=q_type,
            choices=(a, b, c, d),
            correct=correct,
            time_limit_ms=self.PAUSE_DURATION_MS,
        )
        self.root.wait_window(dlg)
        answer = dlg.answer
        chosen = dlg.chosen  # letter or None
        is_correct = dlg.is_correct  # True / False / None

        if answer or chosen:
            cursor.execute(
                """
                INSERT INTO trainee_answers
                    (user_id, training_id, pause_time, question, answer, is_correct)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    self.user_id,
                    self.training_id,
                    pause_time,
                    question,
                    (chosen or answer or ""),
                    1 if is_correct else (0 if is_correct is False else None),
                ),
            )
            conn.commit()
            if is_correct is True:
                messagebox.showinfo("Correct!", "Well done — answer recorded.")
            elif is_correct is False:
                messagebox.showwarning("Incorrect", f"The correct answer was {correct}.")
            else:
                messagebox.showinfo("Saved", "Answer recorded.")
        # Resume playback
        self.play()


class PauseQuestionDialog(tk.Toplevel):
    """Modal dialog shown at a pause point. Supports open-ended + multiple choice,
    with a countdown timer for the 10-second window."""

    def __init__(self, parent, pause_time, question, q_type, choices, correct,
                 time_limit_ms=10000):
        super().__init__(parent)
        self.title(f"Pause Question · at {pause_time}s")
        self.geometry("520x360")
        self.grab_set()
        self.resizable(False, False)

        self.answer = None
        self.chosen = None
        self.is_correct = None
        self._correct = (correct or "").upper() if correct else None
        self._q_type = q_type or "open"
        self._choice_var = tk.StringVar()
        self._remaining_ms = time_limit_ms

        tk.Label(
            self, text="Pause Question", font=("Arial", 14, "bold"),
            fg="#1e3a8a",
        ).pack(pady=(15, 5))
        tk.Label(
            self, text=question, wraplength=460, font=("Arial", 11),
            justify="left",
        ).pack(padx=20, pady=10)

        body = tk.Frame(self)
        body.pack(fill="x", padx=20, pady=5)

        if self._q_type == "mcq":
            letters = ["A", "B", "C", "D"]
            for letter, text in zip(letters, choices):
                if not text:
                    continue
                tk.Radiobutton(
                    body,
                    text=f"{letter}. {text}",
                    variable=self._choice_var,
                    value=letter,
                    font=("Arial", 10),
                    anchor="w",
                    justify="left",
                    wraplength=440,
                ).pack(fill="x", pady=2)
        else:
            tk.Label(body, text="Your answer:", anchor="w").pack(fill="x")
            self._entry = tk.Entry(body)
            self._entry.pack(fill="x")
            self._entry.focus_set()

        footer = tk.Frame(self)
        footer.pack(fill="x", pady=10, padx=20)
        self.lbl_timer = tk.Label(footer, text="", fg="#b00020", font=("Arial", 10, "bold"))
        self.lbl_timer.pack(side=tk.LEFT)
        tk.Button(
            footer, text="Submit", bg="#1e3a8a", fg="white",
            font=("Arial", 11, "bold"), command=self._submit,
        ).pack(side=tk.RIGHT)

        self._tick()

    def _tick(self):
        secs = self._remaining_ms // 1000
        self.lbl_timer.config(text=f"⏳ {secs}s remaining")
        if self._remaining_ms <= 0:
            self._submit(auto=True)
            return
        self._remaining_ms -= 1000
        self.after(1000, self._tick)

    def _submit(self, auto=False):
        if self._q_type == "mcq":
            self.chosen = self._choice_var.get() or None
            if self.chosen and self._correct:
                self.is_correct = self.chosen == self._correct
        else:
            try:
                self.answer = self._entry.get().strip()
            except Exception:
                self.answer = ""
        self.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    root.geometry("820x600")
    VideoPlayer(root, "assets/videos/sample.mp4", 1)
    root.mainloop()
