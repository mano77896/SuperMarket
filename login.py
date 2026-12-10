from tkinter import *
from tkinter import messagebox
import hmac

from db import connect_db, hash_password, verify_password
from modules.theme import ROOT_BG, SURFACE, HEADER, PRIMARY, PRIMARY_DARK, SUCCESS, TEXT

class Login:

    def __init__(self, root):

        self.root = root
        self.root.title("Super Market Billing System")
        self.root.geometry("900x500")
        self.root.resizable(False, False)
        self.root.configure(bg=ROOT_BG)

        title = Label(
            self.root,
            text="SUPER MARKET BILLING SYSTEM",
            bg=HEADER,
            fg="white",
            font=("Arial", 22, "bold"),
            pady=15
        )
        title.pack(fill=X)

        login_frame = Frame(
            self.root,
            bg=SURFACE,
            bd=2,
            relief=RIDGE
        )
        login_frame.place(x=250, y=90, width=400, height=330)

        Label(
            login_frame,
            text="ADMIN LOGIN",
            bg=SURFACE,
            fg=PRIMARY_DARK,
            font=("Arial", 18, "bold")
        ).pack(pady=20)

        Label(
            login_frame,
            text="Username",
            bg=SURFACE,
            font=("Arial", 12)
        ).pack(anchor="w", padx=30)

        self.username = Entry(
            login_frame,
            font=("Arial", 12)
        )
        self.username.pack(fill=X, padx=30, pady=5)

        Label(
            login_frame,
            text="Password",
            bg=SURFACE,
            font=("Arial", 12)
        ).pack(anchor="w", padx=30)

        self.password = Entry(
            login_frame,
            show="*",
            font=("Arial", 12)
        )
        self.password.pack(fill=X, padx=30, pady=5)

        self.show = False

        self.btn_show = Button(
            login_frame,
            text="Show Password",
            command=self.toggle_password,
            bg=PRIMARY,
            fg="white"
        )
        self.btn_show.pack(pady=10)

        Button(
            login_frame,
            text="LOGIN",
            command=self.login,
            bg=SUCCESS,
            fg="white",
            font=("Arial", 12, "bold"),
            width=20
        ).pack(pady=15)

    def toggle_password(self):

        if self.show:
            self.password.config(show="*")
            self.btn_show.config(text="Show Password")
            self.show = False
        else:
            self.password.config(show="")
            self.btn_show.config(text="Hide Password")
            self.show = True

    def login(self):

        user = self.username.get().strip()
        pwd = self.password.get()

        if not user or not pwd:
            messagebox.showerror("Error", "All fields are required.")
            return

        con = connect_db()

        if con is None:
            messagebox.showerror("Database", "Connection Failed.")
            return

        try:
            cur = con.cursor()

            cur.execute("SHOW COLUMNS FROM users LIKE 'password_hash'")
            has_hash_column = cur.fetchone() is not None

            role = "cashier"

            if has_hash_column:
                cur.execute(
                    "SELECT id, password_hash, password, role FROM users WHERE username=%s",
                    (user,),
                )
                row = cur.fetchone()

                if row:
                    user_id, password_hash, legacy_password, role = row
                    valid = verify_password(pwd, password_hash)

                    if not valid and legacy_password:
                        valid = hmac.compare_digest(str(legacy_password), pwd)
                        if valid:
                            cur.execute(
                                "UPDATE users SET password_hash=%s, password=NULL WHERE id=%s",
                                (hash_password(pwd), user_id),
                            )
                            con.commit()
                else:
                    valid = False
            else:
                cur.execute(
                    "SELECT id, password FROM users WHERE username=%s",
                    (user,),
                )
                row = cur.fetchone()

                if row:
                    valid = hmac.compare_digest(str(row[1]), pwd)
                else:
                    valid = False

            if not valid:
                messagebox.showerror(
                    "Login Failed",
                    "Invalid Username or Password",
                )
                return

            messagebox.showinfo("Success", "Login Successful")
            self.root.dashboard_requested = True
            self.root.dashboard_user = user
            self.root.dashboard_role = role or "cashier"
            self.root.destroy()
        except Exception as error:
            messagebox.showerror("Database", "Login could not be completed.")
            print("Login Error:", error)
        finally:
            con.close()


def main():
    root = Tk()
    root.dashboard_requested = False
    Login(root)
    root.mainloop()

    if getattr(root, "dashboard_requested", False):
        import dashboard

        dashboard_root = Tk()
        dashboard.Dashboard(
            dashboard_root,
            username=getattr(root, "dashboard_user", ""),
            role=getattr(root, "dashboard_role", "cashier"),
        )
        dashboard_root.mainloop()


if __name__ == "__main__":
    main()