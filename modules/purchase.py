from tkinter import *
from tkinter import ttk, messagebox
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from datetime import datetime
import uuid

from db import connect_db
from modules.barcode import normalize_barcode
from modules.theme import ROOT_BG, SURFACE, HEADER, PRIMARY, SUCCESS, DANGER, SECONDARY, TEXT


MONEY = Decimal("0.01")


def money(value):
    return Decimal(str(value)).quantize(MONEY, rounding=ROUND_HALF_UP)


def purchase_line_total(quantity, unit_cost, gst_percent):
    subtotal = money(Decimal(str(unit_cost)) * int(quantity))
    gst = money(subtotal * Decimal(str(gst_percent)) / Decimal("100"))
    return money(subtotal + gst), money(subtotal), money(gst)


def outstanding_amount(total, paid):
    balance = money(total) - money(paid)
    return max(balance, Decimal("0"))


class Purchase:

    def __init__(self, root):
        self.root = root
        self.root.title("Super Market Purchase Entry")
        self.root.geometry("1350x700")
        self.root.configure(bg=ROOT_BG)
        self.root.resizable(False, False)

        self.suppliers = {}
        self.products = {}
        self.cart = {}

        Label(self.root, text="PURCHASE ENTRY & STOCK RECEIPT", bg="#2c3e50", fg="white",
              font=("Arial", 22, "bold"), pady=10).pack(fill=X)

        top = Frame(self.root, bg="white", bd=2, relief=RIDGE)
        top.place(x=10, y=60, width=1330, height=150)

        Label(top, text="Supplier", bg="white", font=("Arial", 11, "bold")).place(x=20, y=12)
        self.supplier_name = StringVar()
        self.supplier_combo = ttk.Combobox(top, textvariable=self.supplier_name, state="readonly", width=30)
        self.supplier_combo.place(x=20, y=38)

        Label(top, text="Product Search", bg="white", font=("Arial", 11, "bold")).place(x=310, y=12)
        self.search_text = StringVar()
        search_entry = Entry(top, textvariable=self.search_text, font=("Arial", 11), width=30)
        search_entry.place(x=310, y=38)
        search_entry.bind("<KeyRelease>", lambda event: self.search_product())
        search_entry.bind("<Return>", lambda event: self.scan_product_barcode())

        Label(top, text="Quantity", bg="white", font=("Arial", 11, "bold")).place(x=610, y=12)
        self.quantity = StringVar(value="1")
        Entry(top, textvariable=self.quantity, font=("Arial", 11), width=10).place(x=610, y=38)

        Label(top, text="Unit Cost", bg="white", font=("Arial", 11, "bold")).place(x=720, y=12)
        self.unit_cost = StringVar(value="0.00")
        Entry(top, textvariable=self.unit_cost, font=("Arial", 11), width=12).place(x=720, y=38)

        Button(top, text="ADD", command=self.add_to_cart, bg="#27ae60", fg="white",
               font=("Arial", 11, "bold"), width=10).place(x=865, y=34)
        Button(top, text="REMOVE", command=self.remove_selected, bg="#c0392b", fg="white",
               font=("Arial", 11, "bold"), width=10).place(x=970, y=34)
        Button(top, text="CLEAR", command=self.clear_cart, bg="#7f8c8d", fg="white",
               font=("Arial", 11, "bold"), width=10).place(x=1075, y=34)

        self.product_table = ttk.Treeview(
            top, columns=("id", "barcode", "name", "cost", "gst", "stock"),
            show="headings", height=3,
        )
        for column, text, width in (
            ("id", "ID", 0), ("barcode", "Barcode", 110), ("name", "Product", 240),
            ("cost", "Cost", 90), ("gst", "GST %", 70), ("stock", "Stock", 70),
        ):
            self.product_table.heading(column, text=text)
            self.product_table.column(column, width=width, stretch=(width != 0))
        self.product_table.place(x=310, y=72, width=640, height=68)
        self.product_table.bind("<<TreeviewSelect>>", self.fill_selected_product)

        left = Frame(self.root, bg="white", bd=2, relief=RIDGE)
        left.place(x=10, y=220, width=930, height=470)

        Label(left, text="PURCHASE ITEMS", bg="#34495e", fg="white",
              font=("Arial", 15, "bold"), pady=5).pack(fill=X)

        table_frame = Frame(left)
        table_frame.pack(fill=BOTH, expand=True, padx=10, pady=10)
        scroll_y = Scrollbar(table_frame, orient=VERTICAL)
        scroll_x = Scrollbar(table_frame, orient=HORIZONTAL)
        self.cart_table = ttk.Treeview(
            table_frame,
            columns=("id", "barcode", "name", "cost", "qty", "gst", "tax", "total"),
            show="headings", yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set,
        )
        scroll_y.pack(side=RIGHT, fill=Y)
        scroll_x.pack(side=BOTTOM, fill=X)
        scroll_y.config(command=self.cart_table.yview)
        scroll_x.config(command=self.cart_table.xview)
        for column, text, width in (
            ("id", "ID", 0), ("barcode", "Barcode", 110), ("name", "Product", 220),
            ("cost", "Cost", 100), ("qty", "Qty", 70), ("gst", "GST %", 80),
            ("tax", "Tax", 100), ("total", "Line Total", 120),
        ):
            self.cart_table.heading(column, text=text)
            self.cart_table.column(column, width=width, stretch=(width != 0))
        self.cart_table.pack(fill=BOTH, expand=True)

        summary = Frame(self.root, bg="white", bd=2, relief=RIDGE)
        summary.place(x=950, y=220, width=390, height=470)
        Label(summary, text="PURCHASE SUMMARY", bg="#34495e", fg="white",
              font=("Arial", 15, "bold"), pady=5).pack(fill=X)

        self.subtotal_label = self.summary_row(summary, "Subtotal", 70)
        self.tax_label = self.summary_row(summary, "GST", 110)

        Label(summary, text="Discount", bg="white", font=("Arial", 11, "bold")).place(x=20, y=150)
        self.discount = StringVar(value="0.00")
        Entry(summary, textvariable=self.discount, font=("Arial", 11), width=18).place(x=180, y=147)

        self.total_label = self.summary_row(summary, "TOTAL", 190, 16)

        Label(summary, text="Payment Method", bg="white", font=("Arial", 11, "bold")).place(x=20, y=250)
        self.payment_method = StringVar(value="Cash")
        ttk.Combobox(summary, textvariable=self.payment_method,
                     values=("Cash", "Card", "UPI"), state="readonly", width=16).place(x=180, y=247)

        Label(summary, text="Paid Amount", bg="white", font=("Arial", 11, "bold")).place(x=20, y=290)
        self.paid_amount = StringVar(value="0.00")
        Entry(summary, textvariable=self.paid_amount, font=("Arial", 11), width=18).place(x=180, y=287)

        Label(summary, text="Note", bg="white", font=("Arial", 11, "bold")).place(x=20, y=330)
        self.note = StringVar()
        Entry(summary, textvariable=self.note, font=("Arial", 11), width=18).place(x=180, y=327)

        Button(summary, text="COMPLETE PURCHASE", command=self.complete_purchase,
               bg="#27ae60", fg="white", font=("Arial", 14, "bold"),
               width=24, height=2).place(x=45, y=390)

        self.load_suppliers()
        self.search_product()
        self.refresh_totals()

    def summary_row(self, parent, label, y, font_size=11):
        Label(parent, text=label, bg="white", font=("Arial", font_size, "bold")).place(x=20, y=y)
        value = Label(parent, text="₹0.00", bg="white", fg="#2c3e50",
                      font=("Arial", font_size, "bold"))
        value.place(x=250, y=y)
        return value

    def load_suppliers(self):
        names = []
        con = connect_db()
        if con is not None:
            try:
                cur = con.cursor()
                cur.execute("SELECT id, supplier_name, company_name FROM suppliers ORDER BY supplier_name")
                for supplier_id, name, company in cur.fetchall():
                    display = name if not company else "{} - {}".format(name, company)
                    names.append(display)
                    self.suppliers[display] = supplier_id
            finally:
                con.close()
        self.supplier_combo.config(values=names)

    def search_product(self):
        term = self.search_text.get().strip()
        for item in self.product_table.get_children():
            self.product_table.delete(item)

        con = connect_db()
        if con is None:
            return
        try:
            cur = con.cursor()
            if term:
                cur.execute(
                    """SELECT id, barcode, product_name, purchase_price, gst, quantity
                       FROM products WHERE barcode LIKE %s OR product_name LIKE %s
                       ORDER BY product_name LIMIT 20""",
                    ("%{}%".format(term), "%{}%".format(term)),
                )
            else:
                cur.execute(
                    """SELECT id, barcode, product_name, purchase_price, gst, quantity
                       FROM products ORDER BY product_name LIMIT 20"""
                )
            for row in cur.fetchall():
                self.product_table.insert("", END, values=(
                    row[0], row[1] or "", row[2], "{:.2f}".format(row[3]),
                    "{:.2f}".format(row[4]), row[5],
                ))
        except Exception as error:
            messagebox.showerror("Database Error", str(error))
        finally:
            con.close()

    def fill_selected_product(self, event=None):
        selection = self.product_table.selection()
        if not selection:
            return
        values = self.product_table.item(selection[0], "values")
        self.unit_cost.set(str(values[3]))

    def get_selected_product(self):
        selection = self.product_table.selection()
        if not selection:
            messagebox.showerror("Error", "Select a product from the search results.")
            return None
        values = self.product_table.item(selection[0], "values")
        return {
            "id": int(values[0]), "barcode": values[1], "name": values[2],
            "cost": money(values[3]), "gst": money(values[4]), "stock": int(values[5]),
        }

    def add_to_cart(self):
        product = self.get_selected_product()
        if product is None:
            return
        try:
            quantity = int(self.quantity.get())
            cost = money(self.unit_cost.get())
        except (ValueError, InvalidOperation):
            messagebox.showerror("Error", "Quantity and unit cost must be numeric.")
            return
        if quantity <= 0:
            messagebox.showerror("Error", "Quantity must be greater than zero.")
            return
        if cost < 0:
            messagebox.showerror("Error", "Unit cost cannot be negative.")
            return

        product["cost"] = cost
        if product["id"] in self.cart:
            self.cart[product["id"]]["quantity"] += quantity
        else:
            product["quantity"] = quantity
            self.cart[product["id"]] = product
        self.render_cart()

    def remove_selected(self):
        selection = self.cart_table.selection()
        if not selection:
            messagebox.showerror("Error", "Select a purchase item to remove.")
            return
        values = self.cart_table.item(selection[0], "values")
        del self.cart[int(values[0])]
        self.render_cart()

    def clear_cart(self):
        self.cart.clear()
        self.discount.set("0.00")
        self.paid_amount.set("0.00")
        self.note.set("")
        self.render_cart()

    def render_cart(self):
        for item in self.cart_table.get_children():
            self.cart_table.delete(item)
        for product in self.cart.values():
            line_total, _, tax = purchase_line_total(
                product["quantity"], product["cost"], product["gst"]
            )
            self.cart_table.insert("", END, values=(
                product["id"], product["barcode"], product["name"],
                "{:.2f}".format(product["cost"]), product["quantity"],
                "{:.2f}".format(product["gst"]), "{:.2f}".format(tax),
                "{:.2f}".format(line_total),
            ))
        self.refresh_totals()

    def refresh_totals(self):
        subtotal = Decimal("0")
        tax = Decimal("0")
        for product in self.cart.values():
            line_total, line_subtotal, line_tax = purchase_line_total(
                product["quantity"], product["cost"], product["gst"]
            )
            subtotal += line_subtotal
            tax += line_tax
        try:
            discount = money(self.discount.get())
            if discount < 0:
                discount = Decimal("0")
        except (InvalidOperation, ValueError):
            discount = Decimal("0")
        total = money(subtotal + tax - discount)
        if total < 0:
            total = Decimal("0")
        self.subtotal_label.config(text="₹{:.2f}".format(subtotal))
        self.tax_label.config(text="₹{:.2f}".format(tax))
        self.total_label.config(text="₹{:.2f}".format(total))

    def complete_purchase(self):
        if not self.cart:
            messagebox.showerror("Error", "Add at least one product to the purchase.")
            return

        subtotal = Decimal("0")
        tax = Decimal("0")
        for product in self.cart.values():
            _, line_subtotal, line_tax = purchase_line_total(
                product["quantity"], product["cost"], product["gst"]
            )
            subtotal += line_subtotal
            tax += line_tax

        try:
            discount = money(self.discount.get())
            paid = money(self.paid_amount.get())
        except (InvalidOperation, ValueError):
            messagebox.showerror("Error", "Discount and paid amount must be numeric.")
            return
        if discount < 0:
            messagebox.showerror("Error", "Discount cannot be negative.")
            return

        total = money(subtotal + tax - discount)
        if total < 0:
            total = Decimal("0")
        if paid < 0:
            messagebox.showerror("Error", "Paid amount cannot be negative.")
            return
        if paid > total:
            messagebox.showerror("Payment Error", "Paid amount cannot exceed the purchase total.")
            return

        supplier_id = self.suppliers.get(self.supplier_name.get())
        purchase_no = "PUR-{}-{}".format(datetime.now().strftime("%Y%m%d%H%M%S"), uuid.uuid4().hex[:6].upper())

        con = connect_db()
        if con is None:
            return
        try:
            con.start_transaction()
            cur = con.cursor()
            cur.execute(
                """INSERT INTO purchases
                   (purchase_no, supplier_id, subtotal, tax_amount, discount,
                    total_amount, paid_amount, payment_method, note)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (purchase_no, supplier_id, subtotal, tax, discount, total,
                 paid, self.payment_method.get(), self.note.get().strip() or None),
            )
            purchase_id = cur.lastrowid

            for product_id, product in self.cart.items():
                line_total, _, _ = purchase_line_total(
                    product["quantity"], product["cost"], product["gst"]
                )
                cur.execute(
                    """INSERT INTO purchase_items
                       (purchase_id, product_id, barcode, product_name, quantity,
                        unit_cost, gst_percent, line_total)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                    (purchase_id, product_id, product["barcode"], product["name"],
                     product["quantity"], product["cost"], product["gst"], line_total),
                )
                cur.execute(
                    """UPDATE products
                       SET quantity=quantity+%s,
                           purchase_price=%s,
                           status='Available'
                       WHERE id=%s""",
                    (product["quantity"], product["cost"], product_id),
                )
                cur.execute("SELECT quantity FROM products WHERE id=%s", (product_id,))
                quantity_after = int(cur.fetchone()[0])
                cur.execute(
                    """INSERT INTO stock_movements
                       (product_id, barcode, product_name, movement_type,
                        quantity_change, quantity_after, reference_no, note)
                       VALUES (%s, %s, %s, 'PURCHASE', %s, %s, %s, %s)""",
                    (product_id, product["barcode"], product["name"],
                     product["quantity"], quantity_after, purchase_no, "Supplier purchase"),
                )

            con.commit()
            messagebox.showinfo("Purchase Completed", "Purchase: {}\nTotal: ₹{:.2f}".format(purchase_no, total))
            self.clear_cart()
            self.search_product()
        except Exception as error:
            con.rollback()
            messagebox.showerror("Purchase Failed", str(error))
        finally:
            con.close()

    def scan_product_barcode(self):
        barcode = normalize_barcode(self.search_text.get())
        if not barcode:
            return

        con = connect_db()
        if con is None:
            return
        try:
            cur = con.cursor()
            cur.execute(
                """SELECT id, barcode, product_name, purchase_price, gst, quantity
                   FROM products WHERE barcode=%s LIMIT 1""",
                (barcode,),
            )
            row = cur.fetchone()
        except Exception as error:
            messagebox.showerror("Database Error", str(error))
            return
        finally:
            con.close()

        if row is None:
            messagebox.showerror("Unknown Barcode", "No product found for barcode {}.".format(barcode))
            self.search_text.set("")
            self.search_product()
            return

        try:
            quantity = int(self.quantity.get())
            entered_cost = money(self.unit_cost.get())
            cost = entered_cost if entered_cost > 0 else money(row[3])
        except (ValueError, InvalidOperation):
            messagebox.showerror("Error", "Quantity and unit cost must be numeric.")
            return
        if quantity <= 0:
            messagebox.showerror("Error", "Quantity must be greater than zero.")
            return
        if cost < 0:
            messagebox.showerror("Error", "Unit cost cannot be negative.")
            return

        product = {
            "id": int(row[0]), "barcode": row[1] or "", "name": row[2],
            "cost": cost, "gst": money(row[4]), "stock": int(row[5]),
        }
        if product["id"] in self.cart:
            self.cart[product["id"]]["quantity"] += quantity
        else:
            product["quantity"] = quantity
            self.cart[product["id"]] = product

        self.search_text.set("")
        self.render_cart()
        self.search_product()


if __name__ == "__main__":
    root = Tk()
    Purchase(root)
    root.mainloop()
