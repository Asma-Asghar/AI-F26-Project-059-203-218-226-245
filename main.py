"""Launch the FindMate desktop application."""

import sys
import tkinter as tk
from tkinter import messagebox

from storage import StorageError

def main() -> None:
    try:
        from ui.app import FindMateApp
    except ModuleNotFoundError as exc:
        if exc.name == "customtkinter":
            print("FindMate desktop dependencies are missing. Run: python -m pip install -r requirements.txt", file=sys.stderr)
            raise SystemExit(1) from exc
        raise
    try:
        FindMateApp().mainloop()
    except StorageError as exc:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("FindMate data error", str(exc), parent=root)
        root.destroy()
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
