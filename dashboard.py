from tkinter import *
from tkinter import messagebox
from datetime import datetime

from db import connect_db
from modules.theme import ROOT_BG, SURFACE, HEADER, SIDEBAR, MENU, PRIMARY, PRIMARY_DARK, SUCCESS, WARNING, TEXT, MUTED, BORDER, ACTIVE


class Dashboard:

    def __init__(self, root, username="", role="admin"):

        self.root = root
        self.username = username
        self.role = role.lower() if role else "cashier"
        self.open_windows = {}

        self.root.title("Super Market Billing System")
        self.root.geometry("1350x700")
        self.root.state("zoomed")
        self.root.configure(bg=ROOT_BG)

        topbar = Frame(self.root, bg=HEADER, height=72)
        topbar.pack(fill=X)
        topbar.pack_propagate(False)

        Label(
            topbar,
            text="SUPER MARKET",
            bg=HEADER,
            fg="#ffffff",
            font=("Arial", 20, "bold"),
            padx=24,
        ).pack(side=LEFT, fill=Y)

        Label(
            topbar,
            text="Management Dashboard",
            bg=HEADER,
            fg="#9fb3c8",
            font=("Arial", 11),
        ).pack(side=LEFT, fill=Y, pady=(26, 0))

        self.time_lbl = Label(
            topbar,
            font=("Arial", 11, "bold"),
            bg=HEADER,
            fg="#dbe8f5",
            padx=24,
        )
        self.time_lbl.pack(side=RIGHT, fill=Y)

        self.update_time()

        # ================= SIDEBAR =================
        sidebar = Frame(self.root, bg=SIDEBAR, width=250)
        sidebar.pack(side=LEFT, fill=Y)
        sidebar.pack_propagate(False)

        Label(
            sidebar,
            text="MENU",
            bg=SIDEBAR,
            fg="white",
            font=("Arial", 18, "bold")
        ).pack(pady=(15, 8))

        Label(
            sidebar,
            text="{} ({})".format(self.username or "User", self.role.title()),
            bg=SIDEBAR,
            fg="#cbd3df",
            font=("Arial", 10, "bold")
        ).pack(pady=(0, 8))

        menu_area = Frame(sidebar, bg=SIDEBAR)
        menu_area.pack(fill=BOTH, expand=True, padx=10, pady=(4, 4))

        menu_frame = Frame(menu_area, bg=SIDEBAR)
        menu_frame.pack(fill=BOTH, expand=True)

        self.menu_button(menu_frame, "🏠 Dashboard", self.show_dashboard)
        if self.role == "admin":
            self.menu_button(menu_frame, "📦 Products", lambda: self.open_module("Products", "modules.product", "Product"))
            self.menu_button(menu_frame, "👥 Customers", lambda: self.open_module("Customers", "modules.customer", "Customer"))
            self.menu_button(menu_frame, "🚚 Suppliers", lambda: self.open_module("Suppliers", "modules.supplier", "Supplier"))
            self.menu_button(menu_frame, "📥 Purchases", lambda: self.open_module("Purchases", "modules.purchase", "Purchase"))
            self.menu_button(menu_frame, "📑 Purchase Reports", lambda: self.open_module("Purchase Reports", "modules.purchase_reports", "PurchaseReports"))
            self.menu_button(menu_frame, "📦 Inventory", lambda: self.open_module("Inventory", "modules.inventory", "Inventory"))
            self.menu_button(menu_frame, "💾 Backup & Restore", lambda: self.open_module("Backup", "modules.backup", "Backup"))
        self.menu_button(menu_frame, "🛒 Billing", lambda: self.open_module("Billing", "modules.billing", "Billing"))
        self.menu_button(menu_frame, "↩ Returns", lambda: self.open_module("Returns", "modules.returns", "Returns"))
        if self.role == "admin":
            self.menu_button(menu_frame, "📊 Reports", lambda: self.open_module("Reports", "modules.reports", "Reports"))
            self.menu_button(menu_frame, "⚙ Settings", lambda: self.open_module("Settings", "modules.settings", "Settings"))

        logout_area = Frame(sidebar, bg=SIDEBAR)
        logout_area.pack(side=BOTTOM, fill=X, pady=(8, 12), padx=10)
        self.menu_button(logout_area, "🚪 Logout", self.logout)

        # ================= CONTENT =================
        self.content = Frame(self.root, bg=ROOT_BG)
        self.content.pack(side=LEFT, fill=BOTH, expand=True)

        header = Frame(self.content, bg=SURFACE, height=82)
        header.pack(fill=X, padx=24, pady=(20, 12))
        header.pack_propagate(False)

        Label(
            header,
            text="Dashboard Overview",
            bg="#ffffff",
            fg="#1f2d3d",
            font=("Arial", 20, "bold"),
        ).pack(side=LEFT, padx=22, pady=(14, 0))

        Label(
            header,
            text="Today’s store summary",
            bg="#ffffff",
            fg="#7b8a99",
            font=("Arial", 11),
        ).pack(side=LEFT, pady=(20, 0))

        card_frame = Frame(self.content, bg=ROOT_BG)
        card_frame.pack(fill=BOTH, expand=True, padx=24, pady=(4, 20))
        card_frame.grid_columnconfigure(0, weight=1)
        card_frame.grid_columnconfigure(1, weight=1)
        card_frame.grid_columnconfigure(2, weight=1)

        self.product_card = self.create_card(card_frame, "Products", "0", "#3b82f6", 0, 0, "📦")
        self.customer_card = self.create_card(card_frame, "Customers", "0", "#10b981", 0, 1, "👥")
        self.supplier_card = self.create_card(card_frame, "Suppliers", "0", "#8b5cf6", 0, 2, "🚚")
        self.sales_card = self.create_card(card_frame, "Today's Sales", "₹0", "#f59e0b", 1, 0, "🛒")
        self.purchase_card = self.create_card(card_frame, "Today's Purchases", "₹0", "#14b8a6", 1, 1, "📥")

        self.refresh_cards()

    # ================= MENU BUTTON =================

    def menu_button(self, parent, text, command):
        Button(
            parent,
            text=text,
            font=("Arial", 11, "bold"),
            bg=MENU,
            fg="white",
            activebackground=ACTIVE,
            width=18,
            pady=8,
            relief=FLAT,
            command=command
        ).pack(pady=5, fill=X)

    # ================= CARD =================

    def create_card(self, parent, title, value, color, row, col, icon=""):
        card = Frame(parent, bg="#ffffff", width=300, height=145, bd=0, highlightthickness=1, highlightbackground="#e3eaf2")
        card.grid(row=row, column=col, padx=16, pady=12, sticky="nsew")
        card.grid_propagate(False)

        accent = Frame(card, bg=color, width=7)
        accent.place(x=0, y=0, relheight=1)

        icon_box = Label(
            card,
            text=icon,
            bg="#f1f5f9",
            fg=color,
            font=("Arial", 19),
            width=3,
            height=1,
        )
        icon_box.place(x=28, y=24)

        Label(
            card,
            text=title,
            bg="#ffffff",
            fg="#64748b",
            font=("Arial", 12, "bold"),
        ).place(x=82, y=28)

        value_label = Label(
            card,
            text=value,
            bg="#ffffff",
            fg="#1f2937",
            font=("Arial", 24, "bold"),
        )
        value_label.place(x=82, y=63)

        Label(
            card,
            text="Live store data",
            bg="#ffffff",
            fg="#94a3b8",
            font=("Arial", 9),
        ).place(x=82, y=105)

        return value_label

    def refresh_cards(self):
        counts = {"products": "0", "customers": "0", "suppliers": "0", "sales": "₹0.00", "purchases": "₹0.00"}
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

                cur.execute(
                    """SELECT COALESCE(SUM(total_amount), 0)
                       FROM purchases
                       WHERE DATE(created_at) = CURDATE()"""
                )
                today_purchases = cur.fetchone()[0]

                cur.execute("SELECT setting_value FROM shop_settings WHERE setting_key='low_stock_limit'")
                limit_row = cur.fetchone()
                low_stock_limit = int(limit_row[0]) if limit_row else 10

                cur.execute("SELECT COUNT(*) FROM products WHERE quantity <= %s", (low_stock_limit,))
                low_stock_count = cur.fetchone()[0]

                counts["sales"] = "₹{:.2f} | ⚠ {}".format(today_sales, low_stock_count)
                counts["purchases"] = "₹{:.2f}".format(today_purchases)
            except Exception as error:
                print("Dashboard database error:", error)
            finally:
                con.close()

        self.product_card.config(text=counts["products"])
        self.customer_card.config(text=counts["customers"])
        self.supplier_card.config(text=counts["suppliers"])
        self.sales_card.config(text=counts["sales"])
        self.purchase_card.config(text=counts["purchases"])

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
        try:
            module = importlib.import_module(module_name)
            window_class = getattr(module, class_name)

            window = Toplevel(self.root)
            window_class(window)
        except Exception as error:
            messagebox.showerror("Module Error", "Could not open {}:\n{}".format(title, error))
            return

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