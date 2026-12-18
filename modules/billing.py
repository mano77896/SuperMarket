from tkinter import *
from tkinter import ttk, messagebox
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from datetime import datetime
import uuid

from db import connect_db
from modules.invoice import INVOICE_DIR, generate_invoice_pdf, open_pdf
from modules.barcode import normalize_barcode
from modules.theme import ROOT_BG, SURFACE, HEADER, PRIMARY, SUCCESS, DANGER, SECONDARY, TEXT


MONEY = Decimal("0.01")


def money(value):
    return Decimal(str(value)).quantize(MONEY, rounding=ROUND_HALF_UP)


def cart_pricing_changed(product, current_price, current_gst):
    return (
        money(product["price"]) != money(current_price)
        or money(product["gst"]) != money(current_gst)
    )


class Billing:

    def __init__(self, root):
        self.root = root
        self.root.title("Super Market Billing")
        self.root.geometry("1350x700")
        self.root.configure(bg=ROOT_BG)
        self.root.resizable(False, False)

        self.cart = {}

        title = Label(
            self.root,
            text="BILLING & CHECKOUT",
            bg="#2c3e50",
            fg="white",
            font=("Arial", 22, "bold"),
            pady=10,
        )
        title.pack(fill=X)

        top = Frame(self.root, bg="white", bd=2, relief=RIDGE)
        top.place(x=10, y=60, width=1330, height=130)

        Label(top, text="Customer", bg="white", font=("Arial", 11, "bold")).place(x=20, y=15)
        self.customer_name = StringVar(value="Walk-in Customer")
        self.customer_combo = ttk.Combobox(top, textvariable=self.customer_name, state="readonly", width=28)
        self.customer_combo.place(x=20, y=42)

        Label(top, text="Barcode / Product Search", bg="white", font=("Arial", 11, "bold")).place(x=270, y=15)
        self.search_text = StringVar()
        search_entry = Entry(top, textvariable=self.search_text, font=("Arial", 11), width=30)
        search_entry.place(x=270, y=42)
        search_entry.bind("<Return>", lambda event: self.scan_barcode())
        search_entry.bind("<KeyRelease>", lambda event: self.search_product())

        Label(top, text="Quantity", bg="white", font=("Arial", 11, "bold")).place(x=555, y=15)
        self.quantity = StringVar(value="1")
        Entry(top, textvariable=self.quantity, font=("Arial", 11), width=12).place(x=555, y=42)

        Button(top, text="ADD", command=self.add_to_cart, bg="#27ae60", fg="white",
               font=("Arial", 11, "bold"), width=12).place(x=690, y=38)
        Button(top, text="REMOVE", command=self.remove_selected, bg="#c0392b", fg="white",
               font=("Arial", 11, "bold"), width=12).place(x=820, y=38)
        Button(top, text="CLEAR", command=self.clear_cart, bg="#7f8c8d", fg="white",
               font=("Arial", 11, "bold"), width=12).place(x=950, y=38)

        self.search_table = ttk.Treeview(top, columns=("id", "barcode", "name", "price", "gst", "stock"), show="headings", height=3)
        self.search_table.heading("id", text="ID")
        self.search_table.heading("barcode", text="Barcode")
        self.search_table.heading("name", text="Product")
        self.search_table.heading("price", text="Price")
        self.search_table.heading("gst", text="GST %")
        self.search_table.heading("stock", text="Stock")
        self.search_table.column("id", width=0, stretch=False)
        self.search_table.column("barcode", width=110)
        self.search_table.column("name", width=240)
        self.search_table.column("price", width=90)
        self.search_table.column("gst", width=70)
        self.search_table.column("stock", width=70)
        self.search_table.place(x=270, y=72, width=650, height=48)
        self.search_table.bind("<Double-1>", lambda event: self.add_to_cart())

        cart_frame = Frame(self.root, bg="white", bd=2, relief=RIDGE)
        cart_frame.place(x=10, y=200, width=930, height=490)

        Label(cart_frame, text="CART ITEMS", bg="#34495e", fg="white",
              font=("Arial", 16, "bold"), pady=5).pack(fill=X)

        table_frame = Frame(cart_frame)
        table_frame.pack(fill=BOTH, expand=True, padx=10, pady=10)

        scroll_y = Scrollbar(table_frame, orient=VERTICAL)
        scroll_x = Scrollbar(table_frame, orient=HORIZONTAL)
        self.cart_table = ttk.Treeview(
            table_frame,
            columns=("id", "barcode", "name", "price", "qty", "gst", "tax", "total"),
            show="headings",
            yscrollcommand=scroll_y.set,
            xscrollcommand=scroll_x.set,
        )
        scroll_y.pack(side=RIGHT, fill=Y)
        scroll_x.pack(side=BOTTOM, fill=X)
        scroll_y.config(command=self.cart_table.yview)
        scroll_x.config(command=self.cart_table.xview)

        headings = (
            ("id", "ID", 0), ("barcode", "Barcode", 110), ("name", "Product", 220),
            ("price", "Price", 100), ("qty", "Qty", 70), ("gst", "GST %", 80),
            ("tax", "Tax", 100), ("total", "Line Total", 120),
        )
        for column, text, width in headings:
            self.cart_table.heading(column, text=text)
            self.cart_table.column(column, width=width, stretch=(width != 0))
        self.cart_table.pack(fill=BOTH, expand=True)

        summary = Frame(self.root, bg="white", bd=2, relief=RIDGE)
        summary.place(x=950, y=200, width=390, height=490)

        Label(summary, text="PAYMENT SUMMARY", bg="#34495e", fg="white",
              font=("Arial", 16, "bold"), pady=5).pack(fill=X)

        self.subtotal_label = self.summary_row(summary, "Subtotal", 20)
        self.tax_label = self.summary_row(summary, "GST", 70)
        self.discount_label = self.summary_row(summary, "Discount", 120)

        Label(summary, text="Discount", bg="white", font=("Arial", 11, "bold")).place(x=20, y=175)
        self.discount = StringVar(value="0.00")
        discount_entry = Entry(summary, textvariable=self.discount, font=("Arial", 11), width=18)
        discount_entry.place(x=180, y=172)
        discount_entry.bind("<KeyRelease>", lambda event: self.refresh_totals())

        self.total_label = self.summary_row(summary, "TOTAL", 220, 18)

        Label(summary, text="Payment Method", bg="white", font=("Arial", 11, "bold")).place(x=20, y=285)
        self.payment_method = StringVar(value="Cash")
        ttk.Combobox(summary, textvariable=self.payment_method,
                     values=("Cash", "Card", "UPI"), state="readonly", width=16).place(x=180, y=282)

        Label(summary, text="Paid Amount", bg="white", font=("Arial", 11, "bold")).place(x=20, y=325)
        self.paid_amount = StringVar(value="0.00")
        Entry(summary, textvariable=self.paid_amount, font=("Arial", 12), width=18).place(x=180, y=322)

        self.change_label = self.summary_row(summary, "Change", 365)

        Button(summary, text="COMPLETE SALE", command=self.checkout,
               bg="#27ae60", fg="white", font=("Arial", 14, "bold"),
               width=24, height=2).place(x=45, y=410)

        self.load_customers()
        self.refresh_totals()

    def summary_row(self, parent, label, y, font_size=11):
        Label(parent, text=label, bg="white", font=("Arial", font_size, "bold")).place(x=20, y=y)
        value = Label(parent, text="₹0.00", bg="white", fg="#2c3e50",
                      font=("Arial", font_size, "bold"))
        value.place(x=250, y=y)
        return value

    def load_customers(self):
        names = ["Walk-in Customer"]
        self.customers = {"Walk-in Customer": None}
        con = connect_db()
        if con is not None:
            try:
                cur = con.cursor()
                cur.execute("SELECT id, customer_name, mobile FROM customers ORDER BY customer_name")
                for customer_id, name, mobile in cur.fetchall():
                    display = "{} - {}".format(name, mobile or "")
                    names.append(display)
                    self.customers[display] = customer_id
            except Exception as error:
                print("Billing customer load error:", error)
            finally:
                con.close()
        self.customer_combo.config(values=names)

    def search_product(self):
        term = self.search_text.get().strip()
        for item in self.search_table.get_children():
            self.search_table.delete(item)

        con = connect_db()
        if con is None:
            return

        try:
            cur = con.cursor()
            if term:
                cur.execute(
                    """SELECT id, barcode, product_name, selling_price, gst, quantity
                       FROM products
                       WHERE barcode LIKE %s OR product_name LIKE %s
                       ORDER BY product_name LIMIT 20""",
                    ("%{}%".format(term), "%{}%".format(term)),
                )
            else:
                cur.execute(
                    """SELECT id, barcode, product_name, selling_price, gst, quantity
                       FROM products ORDER BY product_name LIMIT 20"""
                )

            for row in cur.fetchall():
                self.search_table.insert("", END, values=(
                    row[0], row[1] or "", row[2], "{:.2f}".format(row[3]),
                    "{:.2f}".format(row[4]), row[5],
                ))
        except Exception as error:
            messagebox.showerror("Database Error", str(error))
        finally:
            con.close()

    def get_selected_product(self):
        selection = self.search_table.selection()
        if not selection:
            messagebox.showerror("Error", "Select a product from the search results.")
            return None

        values = self.search_table.item(selection[0], "values")
        return {
            "id": int(values[0]),
            "barcode": values[1],
            "name": values[2],
            "price": money(values[3]),
            "gst": money(values[4]),
            "stock": int(values[5]),
        }

    def add_to_cart(self):
        product = self.get_selected_product()
        if product is None:
            return

        try:
            qty = int(self.quantity.get())
        except ValueError:
            messagebox.showerror("Error", "Quantity must be a whole number.")
            return

        if qty <= 0:
            messagebox.showerror("Error", "Quantity must be greater than zero.")
            return

        existing_qty = self.cart.get(product["id"], {}).get("qty", 0)
        if existing_qty + qty > product["stock"]:
            messagebox.showerror("Stock Error", "Only {} units are available.".format(product["stock"]))
            return

        if product["id"] in self.cart:
            self.cart[product["id"]]["qty"] = existing_qty + qty
        else:
            product["qty"] = qty
            self.cart[product["id"]] = product

        self.render_cart()

    def remove_selected(self):
        selection = self.cart_table.selection()
        if not selection:
            messagebox.showerror("Error", "Select a cart item to remove.")
            return
        values = self.cart_table.item(selection[0], "values")
        del self.cart[int(values[0])]
        self.render_cart()

    def clear_cart(self):
        self.cart.clear()
        self.discount.set("0.00")
        self.paid_amount.set("0.00")
        self.render_cart()

    def render_cart(self):
        for item in self.cart_table.get_children():
            self.cart_table.delete(item)

        for product in self.cart.values():
            line_subtotal = money(product["price"] * product["qty"])
            tax = money(line_subtotal * product["gst"] / Decimal("100"))
            line_total = money(line_subtotal + tax)
            self.cart_table.insert("", END, values=(
                product["id"], product["barcode"], product["name"],
                "{:.2f}".format(product["price"]), product["qty"],
                "{:.2f}".format(product["gst"]), "{:.2f}".format(tax),
                "{:.2f}".format(line_total),
            ))

        self.refresh_totals()

    def refresh_totals(self):
        subtotal = Decimal("0")
        tax = Decimal("0")

        for product in self.cart.values():
            line_subtotal = money(product["price"] * product["qty"])
            subtotal += line_subtotal
            tax += money(line_subtotal * product["gst"] / Decimal("100"))

        try:
            discount = money(self.discount.get())
            if discount < 0:
                discount = Decimal("0")
        except (InvalidOperation, ValueError):
            discount = Decimal("0")

        total = money(subtotal + tax - discount)
        if total < 0:
            total = Decimal("0")

        try:
            paid = money(self.paid_amount.get())
            if paid < 0:
                paid = Decimal("0")
            change = money(paid - total)
        except (InvalidOperation, ValueError):
            paid = Decimal("0")
            change = Decimal("0")

        if change < 0:
            change = Decimal("0")

        self.subtotal_label.config(text="₹{:.2f}".format(subtotal))
        self.tax_label.config(text="₹{:.2f}".format(tax))
        self.discount_label.config(text="₹{:.2f}".format(discount))
        self.total_label.config(text="₹{:.2f}".format(total))
        self.change_label.config(text="₹{:.2f}".format(change))

    def checkout(self):
        if not self.cart:
            messagebox.showerror("Error", "Add at least one product to the cart.")
            return

        subtotal = Decimal("0")
        tax = Decimal("0")
        for product in self.cart.values():
            line_subtotal = money(product["price"] * product["qty"])
            subtotal += line_subtotal
            tax += money(line_subtotal * product["gst"] / Decimal("100"))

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

        if paid < total:
            messagebox.showerror("Payment Error", "Paid amount is less than the total.")
            return

        invoice_no = "INV-{}-{}".format(datetime.now().strftime("%Y%m%d%H%M%S"), uuid.uuid4().hex[:6].upper())
        customer_id = self.customers.get(self.customer_name.get())

        con = connect_db()
        if con is None:
            return

        try:
            con.start_transaction()
            cur = con.cursor()
            pricing_updates = {}

            for product_id, product in self.cart.items():
                cur.execute(
                    "SELECT selling_price, gst, quantity FROM products WHERE id=%s FOR UPDATE",
                    (product_id,),
                )
                row = cur.fetchone()
                if row is None:
                    raise RuntimeError("Product no longer exists.")
                current_price = money(row[0])
                current_gst = money(row[1])
                if cart_pricing_changed(product, current_price, current_gst):
                    pricing_updates[product_id] = (current_price, current_gst)
                if int(row[2]) < product["qty"]:
                    raise RuntimeError("Insufficient stock for {}.".format(product["name"]))

            if pricing_updates:
                con.rollback()
                for product_id, (current_price, current_gst) in pricing_updates.items():
                    self.cart[product_id]["price"] = current_price
                    self.cart[product_id]["gst"] = current_gst
                self.render_cart()
                messagebox.showwarning(
                    "Price or GST Updated",
                    "A product's price or GST changed since it was added. The cart has been updated. "
                    "Review the new total and complete the sale again to confirm.",
                )
                return

            cur.execute(
                """INSERT INTO sales
                   (invoice_no, customer_id, subtotal, tax_amount, discount,
                    total_amount, paid_amount, payment_method)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                (invoice_no, customer_id, subtotal, tax, discount, total, paid,
                 self.payment_method.get()),
            )
            sale_id = cur.lastrowid

            for product_id, product in self.cart.items():
                line_subtotal = money(product["price"] * product["qty"])
                line_total = money(line_subtotal + money(line_subtotal * product["gst"] / Decimal("100")))
                cur.execute(
                    """INSERT INTO sale_items
                       (sale_id, product_id, barcode, product_name, quantity,
                        unit_price, gst_percent, line_total)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                    (sale_id, product_id, product["barcode"], product["name"],
                     product["qty"], product["price"], product["gst"], line_total),
                )
                cur.execute(
                    """UPDATE products
                       SET quantity=quantity-%s,
                           status=CASE WHEN quantity-%s <= 0 THEN 'Out of Stock' ELSE 'Available' END
                       WHERE id=%s""",
                    (product["qty"], product["qty"], product_id),
                )
                cur.execute(
                    "SELECT quantity FROM products WHERE id=%s",
                    (product_id,),
                )
                quantity_after = int(cur.fetchone()[0])
                cur.execute(
                    """INSERT INTO stock_movements
                       (product_id, barcode, product_name, movement_type,
                        quantity_change, quantity_after, reference_no, note)
                       VALUES (%s, %s, %s, 'SALE', %s, %s, %s, %s)""",
                    (product_id, product["barcode"], product["name"],
                     -product["qty"], quantity_after, invoice_no, "Sale checkout"),
                )

            con.commit()
            change = money(paid - total)

            pdf_path = None
            pdf_error = None
            try:
                cur.execute("SELECT setting_key, setting_value FROM shop_settings")
                shop = dict(cur.fetchall())

                items = []
                for product_id, product in self.cart.items():
                    line_subtotal = money(product["price"] * product["qty"])
                    line_gst = money(line_subtotal * product["gst"] / Decimal("100"))
                    items.append({
                        "barcode": product["barcode"],
                        "product_name": product["name"],
                        "quantity": product["qty"],
                        "unit_price": product["price"],
                        "gst_percent": product["gst"],
                        "line_total": money(line_subtotal + line_gst),
                    })

                pdf_path = generate_invoice_pdf(
                    INVOICE_DIR / "{}.pdf".format(invoice_no),
                    {
                        "invoice_no": invoice_no,
                        "created_at": datetime.now(),
                        "customer_name": self.customer_name.get(),
                        "payment_method": self.payment_method.get(),
                        "subtotal": subtotal,
                        "tax_amount": tax,
                        "discount": discount,
                        "total_amount": total,
                        "paid_amount": paid,
                        "shop": shop,
                        "items": items,
                    },
                )
                open_pdf(pdf_path)
            except Exception as error:
                pdf_error = str(error)

            message_text = "Invoice: {}\nTotal: ₹{:.2f}\nChange: ₹{:.2f}".format(
                invoice_no, total, change
            )
            if pdf_path:
                message_text += "\n\nPDF saved:\n{}".format(pdf_path)
            elif pdf_error:
                message_text += "\n\nPDF could not be created: {}".format(pdf_error)

            messagebox.showinfo("Sale Completed", message_text)
            self.clear_cart()
            self.search_product()
        except Exception as error:
            con.rollback()
            messagebox.showerror("Checkout Failed", str(error))
        finally:
            con.close()

    def scan_barcode(self):
        barcode = normalize_barcode(self.search_text.get())
        if not barcode:
            return

        con = connect_db()
        if con is None:
            return

        try:
            cur = con.cursor()
            cur.execute(
                """SELECT id, barcode, product_name, selling_price, gst, quantity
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

        product = {
            "id": int(row[0]), "barcode": row[1] or "", "name": row[2],
            "price": money(row[3]), "gst": money(row[4]), "stock": int(row[5]),
        }

        try:
            qty = int(self.quantity.get())
        except ValueError:
            messagebox.showerror("Error", "Quantity must be a whole number.")
            return

        if qty <= 0:
            messagebox.showerror("Error", "Quantity must be greater than zero.")
            return

        existing_qty = self.cart.get(product["id"], {}).get("qty", 0)
        if existing_qty + qty > product["stock"]:
            messagebox.showerror("Stock Error", "Only {} units are available.".format(product["stock"]))
            return

        if product["id"] in self.cart:
            self.cart[product["id"]]["qty"] = existing_qty + qty
        else:
            product["qty"] = qty
            self.cart[product["id"]] = product

        self.search_text.set("")
        self.render_cart()
        self.search_product()


if __name__ == "__main__":
    root = Tk()
    Billing(root)
    root.mainloop()
