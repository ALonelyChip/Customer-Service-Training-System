import tkinter as tk
from database import init_db, seed_roles
from auth import LoginApp

# Init DB on startup
init_db()
seed_roles()
# seed_sample_data() - not needed

root = tk.Tk()
LoginApp(root)
root.mainloop()
