from tkinter import *
from tkinter import ttk, messagebox, filedialog
from datetime import datetime
from pathlib import Path
import os
import shutil
import subprocess

from modules.db import load_env_file
from modules.theme import ROOT_BG, SURFACE, HEADER, PRIMARY, SUCCESS, DANGER, TEXT


PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKUP_DIR = PROJECT_ROOT / "backup" / "database"


def find_mysql_tool(tool_name):
    found = shutil.which(tool_name)
    if found:
        return found

    base = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "MySQL"
    if base.exists():
        matches = list(base.rglob(tool_name + ".exe"))
        if matches:
            matches.sort(key=lambda path: str(path), reverse=True)
            return str(matches[0])
    return None


def database_settings():
    load_env_file()
    return {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": os.getenv("DB_PORT", "3306"),
        "user": os.getenv("DB_USER", "root"),
        "password": os.getenv("DB_PASSWORD", ""),
        "database": os.getenv("DB_NAME", "supermarket"),
    }


def create_database_backup(output_path=None):
    settings = database_settings()
    tool = find_mysql_tool("mysqldump")
    if not tool:
        raise RuntimeError("MySQL mysqldump executable was not found.")

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    if output_path is None:
        name = "supermarket_{}.sql".format(datetime.now().strftime("%Y%m%d_%H%M%S"))
        output_path = BACKUP_DIR / name

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    args = [
        tool,
        "-h", settings["host"],
        "-P", settings["port"],
        "-u" + settings["user"],
        "-p" + settings["password"],
        "--default-character-set=utf8mb4",
        "--routines",
        "--triggers",
        settings["database"],
    ]

    with output_path.open("wb") as backup_file:
        completed = subprocess.run(args, stdout=backup_file, stderr=subprocess.PIPE)
    if completed.returncode != 0:
        error = completed.stderr.decode("utf-8", errors="replace").strip()
        output_path.unlink(missing_ok=True)
        raise RuntimeError(error or "Database backup failed.")

    return str(output_path)


def restore_database_backup(backup_path):
    backup_path = Path(backup_path)
    if not backup_path.exists():
        raise RuntimeError("Backup file was not found.")

    settings = database_settings()
    tool = find_mysql_tool("mysql")
    if not tool:
        raise RuntimeError("MySQL mysql executable was not found.")

    args = [
        tool,
        "-h", settings["host"],
        "-P", settings["port"],
        "-u" + settings["user"],
        "-p" + settings["password"],
        "--default-character-set=utf8mb4",
        settings["database"],
    ]

    with backup_path.open("rb") as backup_file:
        completed = subprocess.run(args, stdin=backup_file, stderr=subprocess.PIPE)
    if completed.returncode != 0:
        error = completed.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(error or "Database restore failed.")


class Backup:

    def __init__(self, root):
        self.root = root
        self.root.title("Super Market Backup & Restore")
        self.root.geometry("900x560")
        self.root.configure(bg=ROOT_BG)

        Label(self.root, text="BACKUP & RESTORE", bg=HEADER, fg="white",
              font=("Arial", 22, "bold"), pady=12).pack(fill=X)

        card = Frame(self.root, bg=SURFACE, bd=2, relief=RIDGE)
        card.place(x=30, y=85, width=840, height=430)

        Label(card, text="Database Safety", bg=SURFACE, fg=TEXT,
              font=("Arial", 18, "bold")).place(x=30, y=25)

        Label(card, text="Create a complete SQL backup or restore a previously saved backup.",
              bg=SURFACE, fg="#7c8795", font=("Arial", 11)).place(x=30, y=60)

        Button(card, text="CREATE BACKUP", command=self.create_backup,
               bg=SUCCESS, fg="white", font=("Arial", 12, "bold"), width=24).place(x=30, y=110)

        Button(card, text="RESTORE BACKUP", command=self.restore_backup,
               bg=DANGER, fg="white", font=("Arial", 12, "bold"), width=24).place(x=300, y=110)

        Button(card, text="OPEN BACKUP FOLDER", command=self.open_backup_folder,
               bg=PRIMARY, fg="white", font=("Arial", 12, "bold"), width=24).place(x=570, y=110)

        Label(card, text="Available Backups", bg=SURFACE, fg=TEXT,
              font=("Arial", 14, "bold")).place(x=30, y=175)

        table_frame = Frame(card)
        table_frame.place(x=30, y=205, width=780, height=180)
        scroll = Scrollbar(table_frame, orient=VERTICAL)
        self.backup_table = ttk.Treeview(
            table_frame,
            columns=("name", "size", "date"),
            show="headings",
            yscrollcommand=scroll.set,
        )
        scroll.pack(side=RIGHT, fill=Y)
        scroll.config(command=self.backup_table.yview)
        self.backup_table.heading("name", text="Backup File")
        self.backup_table.heading("size", text="Size")
        self.backup_table.heading("date", text="Created")
        self.backup_table.column("name", width=430)
        self.backup_table.column("size", width=100)
        self.backup_table.column("date", width=240)
        self.backup_table.pack(fill=BOTH, expand=True)

        Button(card, text="REFRESH", command=self.load_backups,
               bg="#64748b", fg="white", font=("Arial", 10, "bold"), width=12).place(x=30, y=395)

        self.load_backups()

    def load_backups(self):
        for item in self.backup_table.get_children():
            self.backup_table.delete(item)

        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        files = sorted(BACKUP_DIR.glob("*.sql"), key=lambda path: path.stat().st_mtime, reverse=True)
        for path in files:
            size_kb = path.stat().st_size / 1024
            created = datetime.fromtimestamp(path.stat().st_mtime).strftime("%d-%m-%Y %H:%M:%S")
            self.backup_table.insert("", END, values=(path.name, "{:.1f} KB".format(size_kb), created))

    def create_backup(self):
        try:
            path = create_database_backup()
            messagebox.showinfo("Backup Created", "Database backup saved to:\n{}".format(path))
            self.load_backups()
        except Exception as error:
            messagebox.showerror("Backup Failed", str(error))

    def restore_backup(self):
        filename = filedialog.askopenfilename(
            title="Select Database Backup",
            initialdir=str(BACKUP_DIR),
            filetypes=(("SQL Files", "*.sql"),),
        )
        if not filename:
            return

        if not messagebox.askyesno(
            "Confirm Restore",
            "Restoring replaces the current database data. Continue?",
        ):
            return

        try:
            restore_database_backup(filename)
            messagebox.showinfo("Restore Complete", "The database backup was restored successfully.")
        except Exception as error:
            messagebox.showerror("Restore Failed", str(error))

    def open_backup_folder(self):
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(str(BACKUP_DIR))
        else:
            subprocess.Popen(["xdg-open", str(BACKUP_DIR)])


if __name__ == "__main__":
    root = Tk()
    Backup(root)
    root.mainloop()
