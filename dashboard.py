from tkinter import *
from tkinter import messagebox
from datetime import datetime

from db import connect_db


class Dashboard:

    def __init__(self, root, username="", role="admin"):

        self.root = root
        self.username = username
        self.role = role.lower() if role else "cashier"

        self.root.title("Super Market Billing System")
        self.root.geometry("1350x700")
        self.root.state("zoomed")
        self.root.configure(bg="#ecf0f1")

        self.open_windows = {}

        # ================= HEADER =================
        title = Label(
            self.root,
            text="SUPER MARKET BILLING SYSTEM",
            bg="#2c3e50",
            fg="white",
            font=("Arial", 24, "bold"),
            pady=12
        )
        title.pack(fill=X)

        # ================= DATE & TIME =================
        self.time_lbl = Label(
            self.root,
            font=("Arial", 12, "bold"),
            bg="#34495e",
            fg="white",
            pady=5
        )
        self.time_lbl.pack(fill=X)

        self.update_time()

        # ================= SIDEBAR =================
        sidebar = Frame(self.root, bg="#34495e", width=220)
        sidebar.pack(side=LEFT, fill=Y)

        Label(
            sidebar,
            text="MENU",
            bg="#34495e",
            fg="white",
            font=("Arial", 18, "bold")
        ).pack(pady=20)

        Label(
            sidebar,
            text="{} ({})".format(self.username or "User", self.role.title()),
            bg="#34495e",
            fg="#bdc3c7",
            font=("Arial", 10, "bold")
        ).pack(pady=(0, 10))

        self.menu_button(sidebar, "🏠 Dashboard", self.show_dashboard)
        if self.role == "admin":
            self.menu_button(sidebar, "📦 Products", lambda: self.open_module("Products", "modules.product", "Product"))
            self.menu_button(sidebar, "👥 Customers", lambda: self.open_module("Customers", "modules.customer", "Customer"))
            self.menu_button(sidebar, "🚚 Suppliers", lambda: self.open_module("Suppliers", "modules.supplier", "Supplier"))
        self.menu_button(sidebar, "🛒 Billing", lambda: self.open_module("Billing", "modules.billing", "Billing"))
        if self.role == "admin":
            self.menu_button(sidebar, "📊 Reports", lambda: self.open_module("Reports", "modules.reports", "Reports"))
            self.menu_button(sidebar, "⚙ Settings", lambda: self.open_module("Settings", "modules.settings", "Settings"))
        self.menu_button(sidebar, "🚪 Logout", self.logout)

        # ================= CONTENT =================
        self.content = Frame(self.root, bg="#ecf0f1")
        self.content.pack(side=LEFT, fill=BOTH, expand=True)

        Label(
            self.content,
            text="Dashboard",
            bg="#ecf0f1",
            fg="#2c3e50",
            font=("Arial", 22, "bold")
        ).pack(pady=20)

        # ================= CARDS =================
        card_frame = Frame(self.content, bg="#ecf0f1")
        card_frame.pack(pady=20)

        self.product_card = self.create_card(card_frame, "Products", "0", "#3498db", 0, 0)
        self.customer_card = self.create_card(card_frame, "Customers", "0", "#27ae60", 0, 1)
        self.supplier_card = self.create_card(card_frame, "Suppliers", "0", "#9b59b6", 1, 0)
        self.sales_card = self.create_card(card_frame, "Today's Sales", "₹0", "#e67e22", 1, 1)

        self.refresh_cards()

    # ================= MENU BUTTON =================

    def menu_button(self, parent, text, command):
        Button(
            parent,
            text=text,
            font=("Arial", 12, "bold"),
            bg="#2c3e50",
            fg="white",
            activebackground="#1abc9c",
            width=20,
            pady=10,
            relief=FLAT,
            command=command
        ).pack(pady=5)

    # ================= CARD =================

    def create_card(self, parent, title, value, color, row, col):
        card = Frame(parent, bg=color, width=260, height=150)
        card.grid(row=row, column=col, padx=30, pady=20)
        card.grid_propagate(False)

        Label(
            card,
            text=title,
            bg=color,
            fg="white",
            font=("Arial", 18, "bold")
        ).pack(pady=20)

        value_label = Label(
            card,
            text=value,
            bg=color,
            fg="white",
            font=("Arial", 26, "bold")
        )
        value_label.pack()
        return value_label

    def refresh_cards(self):
        counts = {"products": "0", "customers": "0", "suppliers": "0", "sales": "₹0.00"}
        con = connect_db()

        if con is not None:
            try:
                cur = con.cursor()
                for name, table in (
                    ("products", "products"),
                    ("customers", "customers"),
                    ("suppliers", "suppliers"),
                ):
                    cur.execute("SELECT COUNT(*) FROM {}".format(table))
                    counts[name] = str(cur.fetchone()[0])

                cur.execute(
                    """SELECT COALESCE(SUM(total_amount), 0)
                       FROM sales
                       WHERE DATE(created_at) = CURDATE()"""
                )
                today_sales = cur.fetchone()[0]

                cur.execute("SELECT setting_value FROM shop_settings WHERE setting_key='low_stock_limit'")
                limit_row = cur.fetchone()
                low_stock_limit = int(limit_row[0]) if limit_row else 10

                cur.execute("SELECT COUNT(*) FROM products WHERE quantity <= %s", (low_stock_limit,))
                low_stock_count = cur.fetchone()[0]

                counts["sales"] = "₹{:.2f} | ⚠ {}".format(today_sales, low_stock_count)
            except Exception as error:
                print("Dashboard database error:", error)
            finally:
                con.close()

        self.product_card.config(text=counts["products"])
        self.customer_card.config(text=counts["customers"])
        self.supplier_card.config(text=counts["suppliers"])
        self.sales_card.config(text=counts["sales"])

    # ================= OPEN MODULE =================

    def open_module(self, title, module_name, class_name):
        existing = self.open_windows.get(title)
        if existing is not None:
            try:
                existing.lift()
                existing.focus_force()
                return
            except TclError:
                del self.open_windows[title]

        import importlib
        module = importlib.import_module(module_name)
        window_class = getattr(module, class_name)

        window = Toplevel(self.root)
        window_class(window)
        window.title("Super Market Billing System - {} Management".format(title))
        window.transient(self.root)

        self.open_windows[title] = window

        def close_window():
            if title in self.open_windows:
                del self.open_windows[title]
            window.destroy()
            self.refresh_cards()

        window.protocol("WM_DELETE_WINDOW", close_window)

    # ================= SHOW DASHBOARD =================

    def show_dashboard(self):
        self.refresh_cards()
        self.content.lift()

    # ================= FEATURE UNAVAILABLE =================

    def feature_unavailable(self, feature):
        messagebox.showinfo("Coming Soon", "{} module is under development.".format(feature))

    # ================= LOGOUT =================

    def logout(self):
        if not messagebox.askyesno("Logout", "Are you sure you want to logout?"):
            return

        self.root.destroy()

        from login import main as login_main
        login_main()

    # ================= CLOCK =================

    def update_time(self):
        now = datetime.now()
        current = now.strftime("%d-%m-%Y    %I:%M:%S %p")
        self.time_lbl.config(text=current)
        self.root.after(1000, self.update_time)


if __name__ == "__main__":
    root = Tk()
    Dashboard(root)
    root.mainloop()