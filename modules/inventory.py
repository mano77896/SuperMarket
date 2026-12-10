from tkinter import *
from tkinter import ttk, messagebox, filedialog
from datetime import date, timedelta
import csv

from db import connect_db
from modules.theme import ROOT_BG, SURFACE, HEADER, PRIMARY, SUCCESS, DANGER, WARNING, SECONDARY, TEXT


class Inventory:

    def __init__(self, root):
        self.root = root
        self.root.title("Super Market Inventory & Stock Alerts")
        self.root.geometry("1350x700")
        self.root.configure(bg=ROOT_BG)
        self.root.resizable(False, False)

        Label(self.root, text="INVENTORY & STOCK ALERTS", bg="#2c3e50", fg="white",
              font=("Arial", 22, "bold"), pady=10).pack(fill=X)

        cards = Frame(self.root, bg="#ecf0f1")
        cards.place(x=10, y=60, width=1330, height=100)
        self.low_card = self.create_card(cards, "Low Stock", "0", "#e67e22", 0)
        self.out_card = self.create_card(cards, "Out of Stock", "0", "#c0392b", 1)
        self.expiry_card = self.create_card(cards, "Expiring (30 Days)", "0", "#8e44ad", 2)
        self.value_card = self.create_card(cards, "Stock Value", "₹0.00", "#27ae60", 3)

        left = Frame(self.root, bg="white", bd=2, relief=RIDGE)
        left.place(x=10, y=170, width=930, height=520)
        Label(left, text="STOCK STATUS", bg="#34495e", fg="white",
              font=("Arial", 15, "bold"), pady=5).pack(fill=X)

        controls = Frame(left, bg="white")
        controls.pack(fill=X, padx=10, pady=8)
        Button(controls, text="LOW / OUT", command=lambda: self.load_stock("alerts"),
               bg="#e67e22", fg="white", font=("Arial", 10, "bold"), width=14).pack(side=LEFT, padx=5)
        Button(controls, text="EXPIRING", command=self.load_expiring,
               bg="#8e44ad", fg="white", font=("Arial", 10, "bold"), width=14).pack(side=LEFT, padx=5)
        Button(controls, text="SHOW ALL", command=lambda: self.load_stock("all"),
               bg="#2980b9", fg="white", font=("Arial", 10, "bold"), width=14).pack(side=LEFT, padx=5)
        Button(controls, text="EXPORT CSV", command=self.export_csv,
               bg="#27ae60", fg="white", font=("Arial", 10, "bold"), width=14).pack(side=LEFT, padx=5)

        table_frame = Frame(left)
        table_frame.pack(fill=BOTH, expand=True, padx=10, pady=5)
        yscroll = Scrollbar(table_frame, orient=VERTICAL)
        xscroll = Scrollbar(table_frame, orient=HORIZONTAL)
        self.stock_table = ttk.Treeview(
            table_frame,
            columns=("id", "barcode", "name", "category", "stock", "purchase", "selling", "expiry", "status", "value"),
            show="headings", yscrollcommand=yscroll.set, xscrollcommand=xscroll.set,
        )
        yscroll.pack(side=RIGHT, fill=Y)
        xscroll.pack(side=BOTTOM, fill=X)
        yscroll.config(command=self.stock_table.yview)
        xscroll.config(command=self.stock_table.xview)
        for column, text, width in (
            ("id", "ID", 0), ("barcode", "Barcode", 100), ("name", "Product", 220),
            ("category", "Category", 100), ("stock", "Stock", 70),
            ("purchase", "Purchase", 100), ("selling", "Selling", 100),
            ("expiry", "Expiry", 100), ("status", "Status", 100), ("value", "Stock Value", 110),
        ):
            self.stock_table.heading(column, text=text)
            self.stock_table.column(column, width=width, stretch=(width != 0))
        self.stock_table.pack(fill=BOTH, expand=True)

        right = Frame(self.root, bg="white", bd=2, relief=RIDGE)
        right.place(x=950, y=170, width=390, height=520)
        Label(right, text="RECENT STOCK MOVEMENTS", bg="#34495e", fg="white",
              font=("Arial", 15, "bold"), pady=5).pack(fill=X)

        movement_frame = Frame(right)
        movement_frame.pack(fill=BOTH, expand=True, padx=10, pady=10)
        movement_scroll = Scrollbar(movement_frame, orient=VERTICAL)
        self.movement_table = ttk.Treeview(
            movement_frame,
            columns=("date", "product", "type", "change", "after", "reference"),
            show="headings", yscrollcommand=movement_scroll.set,
        )
        movement_scroll.pack(side=RIGHT, fill=Y)
        movement_scroll.config(command=self.movement_table.yview)
        for column, text, width in (
            ("date", "Date", 90), ("product", "Product", 150), ("type", "Type", 70),
            ("change", "Change", 60), ("after", "After", 60), ("reference", "Reference", 100),
        ):
            self.movement_table.heading(column, text=text)
            self.movement_table.column(column, width=width)
        self.movement_table.pack(fill=BOTH, expand=True)

        self.report_rows = []
        self.load_summary()
        self.load_stock("alerts")
        self.load_movements()

    def create_card(self, parent, title, value, color, column):
        card = Frame(parent, bg=color, width=300, height=90)
        card.grid(row=0, column=column, padx=12)
        card.grid_propagate(False)
        Label(card, text=title, bg=color, fg="white", font=("Arial", 13, "bold")).pack(pady=10)
        value_label = Label(card, text=value, bg=color, fg="white", font=("Arial", 20, "bold"))
        value_label.pack()
        return value_label

    def get_low_stock_limit(self, cur):
        cur.execute("SELECT setting_value FROM shop_settings WHERE setting_key='low_stock_limit'")
        row = cur.fetchone()
        try:
            return max(int(row[0]), 0)
        except (TypeError, ValueError):
            return 10

    def load_summary(self):
        con = connect_db()
        if con is None:
            return
        try:
            cur = con.cursor()
            limit = self.get_low_stock_limit(cur)
            cur.execute("SELECT COUNT(*) FROM products WHERE quantity>0 AND quantity<=%s", (limit,))
            low_count = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM products WHERE quantity<=0")
            out_count = cur.fetchone()[0]
            until = date.today() + timedelta(days=30)
            cur.execute("SELECT COUNT(*) FROM products WHERE expiry_date IS NOT NULL AND expiry_date BETWEEN CURDATE() AND %s", (until,))
            expiry_count = cur.fetchone()[0]
            cur.execute("SELECT COALESCE(SUM(quantity*purchase_price),0) FROM products")
            stock_value = cur.fetchone()[0] or 0

            self.low_card.config(text=str(low_count))
            self.out_card.config(text=str(out_count))
            self.expiry_card.config(text=str(expiry_count))
            self.value_card.config(text="₹{:.2f}".format(stock_value))
        except Exception as error:
            messagebox.showerror("Database Error", str(error))
        finally:
            con.close()

    def load_stock(self, mode="alerts"):
        for item in self.stock_table.get_children():
            self.stock_table.delete(item)

        con = connect_db()
        if con is None:
            return
        try:
            cur = con.cursor()
            limit = self.get_low_stock_limit(cur)
            if mode == "alerts":
                cur.execute(
                    """SELECT id, barcode, product_name, category, quantity,
                              purchase_price, selling_price, expiry_date, status
                       FROM products WHERE quantity<=%s
                       ORDER BY quantity ASC, product_name""",
                    (limit,),
                )
            else:
                cur.execute(
                    """SELECT id, barcode, product_name, category, quantity,
                              purchase_price, selling_price, expiry_date, status
                       FROM products ORDER BY product_name"""
                )

            rows = cur.fetchall()
            self.report_rows = []
            for row in rows:
                expiry = row[7].strftime("%d-%m-%Y") if hasattr(row[7], "strftime") else (row[7] or "")
                stock_value = row[4] * row[5]
                status = "Out of Stock" if row[4] <= 0 else (row[8] or "Low Stock")
                values = (
                    row[0], row[1] or "", row[2], row[3] or "", row[4],
                    "{:.2f}".format(row[5]), "{:.2f}".format(row[6]),
                    expiry, status, "{:.2f}".format(stock_value),
                )
                self.stock_table.insert("", END, values=values)
                self.report_rows.append(values)
        except Exception as error:
            messagebox.showerror("Inventory Error", str(error))
        finally:
            con.close()

    def load_expiring(self):
        for item in self.stock_table.get_children():
            self.stock_table.delete(item)

        con = connect_db()
        if con is None:
            return
        try:
            cur = con.cursor()
            until = date.today() + timedelta(days=30)
            cur.execute(
                """SELECT id, barcode, product_name, category, quantity,
                          purchase_price, selling_price, expiry_date, status
                   FROM products
                   WHERE expiry_date IS NOT NULL AND expiry_date BETWEEN CURDATE() AND %s
                   ORDER BY expiry_date""",
                (until,),
            )
            rows = cur.fetchall()
            self.report_rows = []
            for row in rows:
                expiry = row[7].strftime("%d-%m-%Y") if hasattr(row[7], "strftime") else row[7]
                values = (
                    row[0], row[1] or "", row[2], row[3] or "", row[4],
                    "{:.2f}".format(row[5]), "{:.2f}".format(row[6]), expiry,
                    row[8] or "Available", "{:.2f}".format(row[4] * row[5]),
                )
                self.stock_table.insert("", END, values=values)
                self.report_rows.append(values)
        except Exception as error:
            messagebox.showerror("Inventory Error", str(error))
        finally:
            con.close()

    def load_movements(self):
        for item in self.movement_table.get_children():
            self.movement_table.delete(item)

        con = connect_db()
        if con is None:
            return
        try:
            cur = con.cursor()
            cur.execute(
                """SELECT created_at, product_name, movement_type,
                          quantity_change, quantity_after, reference_no
                   FROM stock_movements ORDER BY created_at DESC LIMIT 100"""
            )
            for row in cur.fetchall():
                created = row[0].strftime("%d-%m %H:%M") if hasattr(row[0], "strftime") else str(row[0])
                change = "{:+d}".format(row[3])
                self.movement_table.insert("", END, values=(created, row[1], row[2], change, row[4], row[5] or ""))
        except Exception as error:
            if "stock_movements" not in str(error):
                messagebox.showerror("Stock History Error", str(error))
        finally:
            con.close()

    def export_csv(self):
        if not self.report_rows:
            messagebox.showinfo("Export", "No inventory rows to export.")
            return
        filename = filedialog.asksaveasfilename(
            title="Export Inventory Report", defaultextension=".csv",
            filetypes=(("CSV Files", "*.csv"),),
            initialfile="inventory_report_{}.csv".format(date.today().strftime("%Y%m%d")),
        )
        if not filename:
            return
        try:
            with open(filename, "w", newline="", encoding="utf-8") as csv_file:
                writer = csv.writer(csv_file)
                writer.writerow(("ID", "Barcode", "Product", "Category", "Stock", "Purchase", "Selling", "Expiry", "Status", "Stock Value"))
                writer.writerows(self.report_rows)
            messagebox.showinfo("Export Successful", "Inventory report saved to:\n{}".format(filename))
        except Exception as error:
            messagebox.showerror("Export Failed", str(error))


if __name__ == "__main__":
    root = Tk()
    Inventory(root)
    root.mainloop()
