import tkinter as tk

from database import init_db, seed_roles, seed_superadmin
from auth import LoginApp

# Init DB on startup
init_db()
seed_roles()
seed_superadmin()

root = tk.Tk()
LoginApp(root)
root.mainloop()
