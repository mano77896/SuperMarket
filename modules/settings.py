from tkinter import *
from tkinter import ttk, messagebox

from db import connect_db, hash_password
from modules.theme import ROOT_BG, SURFACE, HEADER, PRIMARY, SUCCESS, DANGER, SECONDARY, TEXT


class Settings:

    def __init__(self, root):
        self.root = root
        self.root.title("Super Market Settings")
        self.root.geometry("1000x650")
        self.root.configure(bg=ROOT_BG)
        self.root.resizable(False, False)

        title = Label(self.root, text="SETTINGS & USER MANAGEMENT", bg="#2c3e50",
                      fg="white", font=("Arial", 22, "bold"), pady=10)
        title.pack(fill=X)

        left = Frame(self.root, bg="white", bd=2, relief=RIDGE)
        left.place(x=10, y=60, width=450, height=580)
        Label(left, text="SHOP SETTINGS", bg="#34495e", fg="white",
              font=("Arial", 15, "bold"), pady=5).pack(fill=X)

        form = Frame(left, bg="white")
        form.place(x=20, y=55, width=410, height=400)

        self.shop_name = StringVar()
        self.shop_address = StringVar()
        self.shop_phone = StringVar()
        self.shop_gst = StringVar()
        self.low_stock_limit = StringVar()

        fields = (
            ("Shop Name", self.shop_name),
            ("Address", self.shop_address),
            ("Phone", self.shop_phone),
            ("GST Number", self.shop_gst),
            ("Low Stock Limit", self.low_stock_limit),
        )
        for row, (label, variable) in enumerate(fields):
            Label(form, text=label, bg="white", font=("Arial", 11, "bold")).grid(
                row=row, column=0, sticky=W, pady=12)
            Entry(form, textvariable=variable, width=32, font=("Arial", 11)).grid(
                row=row, column=1, pady=12, padx=10)

        Button(left, text="SAVE SHOP SETTINGS", command=self.save_shop_settings,
               bg="#27ae60", fg="white", font=("Arial", 11, "bold"), width=24).place(x=120, y=320)

        right = Frame(self.root, bg="white", bd=2, relief=RIDGE)
        right.place(x=470, y=60, width=520, height=580)
        Label(right, text="USERS", bg="#34495e", fg="white",
              font=("Arial", 15, "bold"), pady=5).pack(fill=X)

        user_form = Frame(right, bg="white")
        user_form.place(x=15, y=55, width=490, height=180)

        self.user_id = None
        self.username = StringVar()
        self.password = StringVar()
        self.role = StringVar(value="cashier")

        Label(user_form, text="Username", bg="white", font=("Arial", 11, "bold")).grid(row=0, column=0, pady=8, sticky=W)
        Entry(user_form, textvariable=self.username, width=20, font=("Arial", 11)).grid(row=0, column=1, padx=8)

        Label(user_form, text="Password", bg="white", font=("Arial", 11, "bold")).grid(row=1, column=0, pady=8, sticky=W)
        Entry(user_form, textvariable=self.password, show="*", width=20, font=("Arial", 11)).grid(row=1, column=1, padx=8)

        Label(user_form, text="Role", bg="white", font=("Arial", 11, "bold")).grid(row=2, column=0, pady=8, sticky=W)
        ttk.Combobox(user_form, textvariable=self.role, values=("admin", "cashier"),
                     state="readonly", width=18).grid(row=2, column=1, padx=8)

        Button(user_form, text="SAVE", command=self.save_user, bg="#27ae60", fg="white",
               font=("Arial", 10, "bold"), width=10).grid(row=0, column=2, padx=5)
        Button(user_form, text="CLEAR", command=self.clear_user, bg="#7f8c8d", fg="white",
               font=("Arial", 10, "bold"), width=10).grid(row=1, column=2, padx=5)
        Button(user_form, text="DELETE", command=self.delete_user, bg="#c0392b", fg="white",
               font=("Arial", 10, "bold"), width=10).grid(row=2, column=2, padx=5)

        table_frame = Frame(right)
        table_frame.place(x=15, y=245, width=490, height=315)
        scroll_y = Scrollbar(table_frame, orient=VERTICAL)
        scroll_x = Scrollbar(table_frame, orient=HORIZONTAL)
        self.user_table = ttk.Treeview(
            table_frame,
            columns=("id", "username", "role", "created"),
            show="headings",
            yscrollcommand=scroll_y.set,
            xscrollcommand=scroll_x.set,
        )
        scroll_y.pack(side=RIGHT, fill=Y)
        scroll_x.pack(side=BOTTOM, fill=X)
        scroll_y.config(command=self.user_table.yview)
        scroll_x.config(command=self.user_table.xview)
        for column, text, width in (
            ("id", "ID", 40), ("username", "Username", 180),
            ("role", "Role", 100), ("created", "Created", 140),
        ):
            self.user_table.heading(column, text=text)
            self.user_table.column(column, width=width, stretch=(width != 0))
        self.user_table.pack(fill=BOTH, expand=True)
        self.user_table.bind("<ButtonRelease-1>", self.select_user)

        self.load_shop_settings()
        self.load_users()

    def load_shop_settings(self):
        defaults = {
            "shop_name": "", "shop_address": "", "shop_phone": "",
            "shop_gst": "", "low_stock_limit": "10",
        }
        con = connect_db()
        if con is not None:
            try:
                cur = con.cursor()
                cur.execute("SELECT setting_key, setting_value FROM shop_settings")
                for key, value in cur.fetchall():
                    defaults[key] = value
            except Exception as error:
                print("Shop settings load error:", error)
            finally:
                con.close()

        self.shop_name.set(defaults["shop_name"])
        self.shop_address.set(defaults["shop_address"])
        self.shop_phone.set(defaults["shop_phone"])
        self.shop_gst.set(defaults["shop_gst"])
        self.low_stock_limit.set(defaults["low_stock_limit"])

    def save_shop_settings(self):
        try:
            limit = int(self.low_stock_limit.get())
        except ValueError:
            messagebox.showerror("Error", "Low stock limit must be a whole number.")
            return
        if limit < 0:
            messagebox.showerror("Error", "Low stock limit cannot be negative.")
            return

        values = {
            "shop_name": self.shop_name.get().strip(),
            "shop_address": self.shop_address.get().strip(),
            "shop_phone": self.shop_phone.get().strip(),
            "shop_gst": self.shop_gst.get().strip(),
            "low_stock_limit": str(limit),
        }

        con = connect_db()
        if con is None:
            return
        try:
            cur = con.cursor()
            for key, value in values.items():
                cur.execute(
                    """INSERT INTO shop_settings (setting_key, setting_value)
                       VALUES (%s, %s)
                       ON DUPLICATE KEY UPDATE setting_value=VALUES(setting_value)""",
                    (key, value),
                )
            con.commit()
            messagebox.showinfo("Success", "Shop settings saved.")
        except Exception as error:
            con.rollback()
            messagebox.showerror("Database Error", str(error))
        finally:
            con.close()

    def load_users(self):
        for item in self.user_table.get_children():
            self.user_table.delete(item)

        con = connect_db()
        if con is None:
            return
        try:
            cur = con.cursor()
            cur.execute("SELECT id, username, role, created_at FROM users ORDER BY username")
            for user_id, username, role, created in cur.fetchall():
                created_text = created.strftime("%d-%m-%Y") if hasattr(created, "strftime") else str(created)
                self.user_table.insert("", END, values=(user_id, username, role or "cashier", created_text))
        except Exception as error:
            messagebox.showerror("Database Error", str(error))
        finally:
            con.close()

    def select_user(self, event):
        selection = self.user_table.selection()
        if not selection:
            return
        values = self.user_table.item(selection[0], "values")
        self.user_id = int(values[0])
        self.username.set(values[1])
        self.password.set("")
        self.role.set(values[2])

    def clear_user(self):
        self.user_id = None
        self.username.set("")
        self.password.set("")
        self.role.set("cashier")

    def save_user(self):
        username = self.username.get().strip()
        password = self.password.get()
        role = self.role.get()

        if not username:
            messagebox.showerror("Error", "Username is required.")
            return
        if self.user_id is None and not password:
            messagebox.showerror("Error", "Password is required for a new user.")
            return

        con = connect_db()
        if con is None:
            return
        try:
            cur = con.cursor()
            if self.user_id is None:
                cur.execute(
                    """INSERT INTO users (username, password_hash, role)
                       VALUES (%s, %s, %s)""",
                    (username, hash_password(password), role),
                )
            else:
                if password:
                    cur.execute(
                        "UPDATE users SET username=%s, password_hash=%s, password=NULL, role=%s WHERE id=%s",
                        (username, hash_password(password), role, self.user_id),
                    )
                else:
                    cur.execute(
                        "UPDATE users SET username=%s, role=%s WHERE id=%s",
                        (username, role, self.user_id),
                    )
            con.commit()
            messagebox.showinfo("Success", "User saved successfully.")
            self.clear_user()
            self.load_users()
        except Exception as error:
            con.rollback()
            messagebox.showerror("Database Error", str(error))
        finally:
            con.close()

    def delete_user(self):
        if self.user_id is None:
            messagebox.showerror("Error", "Select a user to delete.")
            return
        if not messagebox.askyesno("Delete User", "Delete the selected user?"):
            return

        con = connect_db()
        if con is None:
            return
        try:
            cur = con.cursor()
            cur.execute("SELECT COUNT(*) FROM users WHERE role='admin'")
            admin_count = cur.fetchone()[0]
            cur.execute("SELECT role FROM users WHERE id=%s", (self.user_id,))
            selected_role = cur.fetchone()

            if selected_role and selected_role[0] == "admin" and admin_count <= 1:
                messagebox.showerror("Error", "At least one administrator is required.")
                return

            cur.execute("DELETE FROM users WHERE id=%s", (self.user_id,))
            con.commit()
            messagebox.showinfo("Success", "User deleted.")
            self.clear_user()
            self.load_users()
        except Exception as error:
            con.rollback()
            messagebox.showerror("Database Error", str(error))
        finally:
            con.close()


if __name__ == "__main__":
    root = Tk()
    Settings(root)
    root.mainloop()
