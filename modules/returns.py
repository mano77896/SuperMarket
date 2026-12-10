from tkinter import *
from tkinter import ttk, messagebox
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from datetime import datetime
import uuid

from db import connect_db
from modules.theme import ROOT_BG, SURFACE, HEADER, PRIMARY, SUCCESS, DANGER, SECONDARY, TEXT


MONEY = Decimal("0.01")


def money(value):
    return Decimal(str(value)).quantize(MONEY, rounding=ROUND_HALF_UP)


def refundable_quantity(original_quantity, already_returned):
    return max(int(original_quantity) - int(already_returned), 0)


def refund_line_amount(quantity, unit_price, gst_percent):
    subtotal = money(Decimal(str(unit_price)) * int(quantity))
    tax = money(subtotal * Decimal(str(gst_percent)) / Decimal("100"))
    return money(subtotal + tax)


class Returns:

    def __init__(self, root):
        self.root = root
        self.root.title("Super Market Returns & Refunds")
        self.root.geometry("1350x700")
        self.root.configure(bg=ROOT_BG)
        self.root.resizable(False, False)

        self.sale = None
        self.return_cart = {}

        Label(
            self.root, text="RETURNS & REFUNDS", bg="#2c3e50", fg="white",
            font=("Arial", 22, "bold"), pady=10,
        ).pack(fill=X)

        search = Frame(self.root, bg="white", bd=2, relief=RIDGE)
        search.place(x=10, y=60, width=1330, height=70)

        Label(search, text="Invoice Number", bg="white", font=("Arial", 11, "bold")).place(x=20, y=12)
        self.invoice_search = StringVar()
        search_entry = Entry(search, textvariable=self.invoice_search, font=("Arial", 11), width=30)
        search_entry.place(x=20, y=38)
        search_entry.bind("<Return>", lambda event: self.load_invoice())

        Button(search, text="LOAD INVOICE", command=self.load_invoice, bg="#2980b9", fg="white",
               font=("Arial", 11, "bold"), width=15).place(x=270, y=34)

        self.invoice_label = Label(search, text="No invoice loaded", bg="white", fg="#7f8c8d",
                                   font=("Arial", 11, "bold"))
        self.invoice_label.place(x=420, y=38)

        left = Frame(self.root, bg="white", bd=2, relief=RIDGE)
        left.place(x=10, y=140, width=810, height=550)

        Label(left, text="INVOICE ITEMS", bg="#34495e", fg="white",
              font=("Arial", 15, "bold"), pady=5).pack(fill=X)

        table_frame = Frame(left)
        table_frame.pack(fill=BOTH, expand=True, padx=10, pady=10)
        scroll_y = Scrollbar(table_frame, orient=VERTICAL)
        self.item_table = ttk.Treeview(
            table_frame,
            columns=("sale_item_id", "product_id", "barcode", "product", "sold", "returned", "available", "price", "gst"),
            show="headings", yscrollcommand=scroll_y.set,
        )
        scroll_y.pack(side=RIGHT, fill=Y)
        scroll_y.config(command=self.item_table.yview)
        for column, text, width in (
            ("sale_item_id", "Sale Item", 0), ("product_id", "Product", 0),
            ("barcode", "Barcode", 100), ("product", "Product", 220),
            ("sold", "Sold", 70), ("returned", "Returned", 70),
            ("available", "Available", 80), ("price", "Price", 100),
            ("gst", "GST %", 70),
        ):
            self.item_table.heading(column, text=text)
            self.item_table.column(column, width=width, stretch=(width != 0))
        self.item_table.pack(fill=BOTH, expand=True)

        controls = Frame(left, bg="white")
        controls.pack(fill=X, padx=10, pady=5)
        Label(controls, text="Return Quantity", bg="white", font=("Arial", 11, "bold")).grid(row=0, column=0, padx=5)
        self.return_quantity = StringVar(value="1")
        Entry(controls, textvariable=self.return_quantity, width=10, font=("Arial", 11)).grid(row=0, column=1, padx=5)
        Button(controls, text="ADD RETURN", command=self.add_return, bg="#27ae60", fg="white",
               font=("Arial", 11, "bold"), width=15).grid(row=0, column=2, padx=10)

        right = Frame(self.root, bg="white", bd=2, relief=RIDGE)
        right.place(x=830, y=140, width=510, height=550)

        Label(right, text="RETURN SUMMARY", bg="#34495e", fg="white",
              font=("Arial", 15, "bold"), pady=5).pack(fill=X)

        return_frame = Frame(right)
        return_frame.pack(fill=BOTH, expand=True, padx=10, pady=10)
        scroll = Scrollbar(return_frame, orient=VERTICAL)
        self.return_table = ttk.Treeview(
            return_frame, columns=("sale_item_id", "product", "qty", "amount"),
            show="headings", yscrollcommand=scroll.set,
        )
        scroll.pack(side=RIGHT, fill=Y)
        scroll.config(command=self.return_table.yview)
        for column, text, width in (
            ("sale_item_id", "Sale Item", 0), ("product", "Product", 230),
            ("qty", "Qty", 70), ("amount", "Refund", 120),
        ):
            self.return_table.heading(column, text=text)
            self.return_table.column(column, width=width, stretch=(width != 0))
        self.return_table.pack(fill=BOTH, expand=True)

        Button(right, text="REMOVE SELECTED", command=self.remove_return, bg="#c0392b", fg="white",
               font=("Arial", 10, "bold"), width=18).place(x=20, y=290)

        Label(right, text="Reason", bg="white", font=("Arial", 11, "bold")).place(x=20, y=330)
        self.reason = StringVar()
        Entry(right, textvariable=self.reason, width=38, font=("Arial", 11)).place(x=20, y=355)

        Label(right, text="Refund Method", bg="white", font=("Arial", 11, "bold")).place(x=20, y=395)
        self.refund_method = StringVar(value="Cash")
        ttk.Combobox(right, textvariable=self.refund_method, values=("Cash", "Card", "UPI"),
                     state="readonly", width=16).place(x=170, y=392)

        self.refund_label = Label(right, text="Refund: ₹0.00", bg="white", fg="#27ae60",
                                  font=("Arial", 16, "bold"))
        self.refund_label.place(x=20, y=430)

        Button(right, text="COMPLETE REFUND", command=self.complete_refund, bg="#27ae60", fg="white",
               font=("Arial", 14, "bold"), width=24, height=2).place(x=100, y=475)

    def load_invoice(self):
        invoice = self.invoice_search.get().strip().upper()
        if not invoice:
            messagebox.showerror("Error", "Enter an invoice number.")
            return

        con = connect_db()
        if con is None:
            return

        for item in self.item_table.get_children():
            self.item_table.delete(item)
        self.return_cart.clear()
        self.render_return_cart()

        try:
            cur = con.cursor()
            cur.execute(
                """SELECT id, invoice_no, created_at, subtotal, tax_amount,
                          discount, total_amount, paid_amount, payment_method
                   FROM sales WHERE UPPER(invoice_no)=%s""",
                (invoice,),
            )
            sale = cur.fetchone()

            if sale is None:
                cur.execute(
                    """SELECT id, invoice_no, created_at, subtotal, tax_amount,
                              discount, total_amount, paid_amount, payment_method
                       FROM sales WHERE UPPER(invoice_no) LIKE %s
                       ORDER BY id DESC LIMIT 1""",
                    ("%{}%".format(invoice),),
                )
                sale = cur.fetchone()
                if sale is None:
                    self.sale = None
                    self.invoice_label.config(text="Invoice not found", fg="#c0392b")
                    messagebox.showerror("Error", "Invoice not found.")
                    return

            self.sale = {
                "id": sale[0], "invoice_no": sale[1], "created_at": sale[2],
                "subtotal": sale[3], "tax_amount": sale[4], "discount": sale[5],
                "total_amount": sale[6], "paid_amount": sale[7], "payment_method": sale[8],
            }
            created = sale[2]
            date_text = created.strftime("%d-%m-%Y %H:%M") if hasattr(created, "strftime") else str(created)
            self.invoice_label.config(
                text="{} | {} | Total ₹{:.2f}".format(sale[1], date_text, sale[6]),
                fg="#27ae60",
            )

            cur.execute(
                """SELECT si.id, si.product_id, si.barcode, si.product_name,
                          si.quantity, si.unit_price, si.gst_percent,
                          COALESCE(SUM(ri.quantity), 0)
                   FROM sale_items si
                   LEFT JOIN refund_items ri ON ri.sale_item_id=si.id
                   WHERE si.sale_id=%s
                   GROUP BY si.id, si.product_id, si.barcode, si.product_name,
                            si.quantity, si.unit_price, si.gst_percent
                   ORDER BY si.id""",
                (sale[0],),
            )
            rows = cur.fetchall()
            for row in rows:
                available = refundable_quantity(row[4], row[7])
                self.item_table.insert("", END, values=(
                    row[0], row[1] or "", row[2] or "", row[3], row[4], row[7],
                    available, "{:.2f}".format(row[5]), "{:.2f}".format(row[6]),
                ))
            if rows:
                self.invoice_label.config(text="{} | {} | Total ₹{:.2f} | {} item(s)".format(
                    sale[1], date_text, sale[6], len(rows)
                ), fg="#27ae60")
            else:
                self.invoice_label.config(text="{} | No sale items found".format(sale[1]), fg="#c0392b")
        except Exception as error:
            messagebox.showerror("Database Error", str(error))
        finally:
            con.close()

    def add_return(self):
        if self.sale is None:
            messagebox.showerror("Error", "Load an invoice first.")
            return

        selection = self.item_table.selection()
        if not selection:
            messagebox.showerror("Error", "Select an invoice item.")
            return

        values = self.item_table.item(selection[0], "values")
        sale_item_id = int(values[0])
        available = int(values[6])

        try:
            quantity = int(self.return_quantity.get())
        except ValueError:
            messagebox.showerror("Error", "Return quantity must be a whole number.")
            return

        if quantity <= 0:
            messagebox.showerror("Error", "Return quantity must be greater than zero.")
            return

        already_in_cart = self.return_cart.get(sale_item_id, {}).get("quantity", 0)
        if already_in_cart + quantity > available:
            messagebox.showerror("Return Error", "Only {} units are refundable.".format(available))
            return

        price = money(values[7])
        gst = money(values[8])
        amount = refund_line_amount(quantity, price, gst)

        if sale_item_id in self.return_cart:
            current = self.return_cart[sale_item_id]
            current["quantity"] += quantity
            current["amount"] = refund_line_amount(current["quantity"], price, gst)
        else:
            self.return_cart[sale_item_id] = {
                "sale_item_id": sale_item_id,
                "product_id": int(values[1]) if values[1] else None,
                "barcode": values[2],
                "product_name": values[3],
                "quantity": quantity,
                "unit_price": price,
                "gst_percent": gst,
                "amount": amount,
            }

        self.render_return_cart()

    def remove_return(self):
        selection = self.return_table.selection()
        if not selection:
            messagebox.showerror("Error", "Select a return item.")
            return
        values = self.return_table.item(selection[0], "values")
        del self.return_cart[int(values[0])]
        self.render_return_cart()

    def render_return_cart(self):
        for item in self.return_table.get_children():
            self.return_table.delete(item)

        total = Decimal("0")
        for item in self.return_cart.values():
            total += item["amount"]
            self.return_table.insert("", END, values=(
                item["sale_item_id"], item["product_name"], item["quantity"],
                "{:.2f}".format(item["amount"]),
            ))
        self.refund_label.config(text="Refund: ₹{:.2f}".format(money(total)))

    def complete_refund(self):
        if self.sale is None:
            messagebox.showerror("Error", "Load an invoice first.")
            return
        if not self.return_cart:
            messagebox.showerror("Error", "Add at least one item to the return.")
            return

        total = money(sum((item["amount"] for item in self.return_cart.values()), Decimal("0")))
        reason = self.reason.get().strip()
        refund_no = "REF-{}-{}".format(datetime.now().strftime("%Y%m%d%H%M%S"), uuid.uuid4().hex[:6].upper())

        con = connect_db()
        if con is None:
            return

        try:
            con.start_transaction()
            cur = con.cursor()

            for sale_item_id, item in self.return_cart.items():
                cur.execute(
                    """SELECT si.quantity, si.product_id,
                              COALESCE((SELECT SUM(ri.quantity)
                                        FROM refund_items ri
                                        WHERE ri.sale_item_id=si.id), 0)
                       FROM sale_items si WHERE si.id=%s AND si.sale_id=%s FOR UPDATE""",
                    (sale_item_id, self.sale["id"]),
                )
                row = cur.fetchone()
                if row is None:
                    raise RuntimeError("Original sale item could not be found.")

                sold, product_id, returned = row
                available = refundable_quantity(sold, returned)
                if item["quantity"] > available:
                    raise RuntimeError("Return quantity exceeds available quantity for {}.".format(item["product_name"]))

            cur.execute(
                """INSERT INTO refunds
                   (refund_no, sale_id, refund_amount, reason, refund_method)
                   VALUES (%s, %s, %s, %s, %s)""",
                (refund_no, self.sale["id"], total, reason or None, self.refund_method.get()),
            )
            refund_id = cur.lastrowid

            for sale_item_id, item in self.return_cart.items():
                cur.execute(
                    """INSERT INTO refund_items
                       (refund_id, sale_item_id, product_id, barcode, product_name,
                        quantity, unit_price, gst_percent, refund_amount)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                    (refund_id, sale_item_id, item["product_id"], item["barcode"],
                     item["product_name"], item["quantity"], item["unit_price"],
                     item["gst_percent"], item["amount"]),
                )

                if item["product_id"]:
                    cur.execute(
                        """UPDATE products
                           SET quantity=quantity+%s,
                               status=CASE WHEN quantity+%s > 0 THEN 'Available' ELSE status END
                           WHERE id=%s""",
                        (item["quantity"], item["quantity"], item["product_id"]),
                    )
                    cur.execute("SELECT quantity FROM products WHERE id=%s", (item["product_id"],))
                    quantity_after = int(cur.fetchone()[0])
                    cur.execute(
                        """INSERT INTO stock_movements
                           (product_id, barcode, product_name, movement_type,
                            quantity_change, quantity_after, reference_no, note)
                           VALUES (%s, %s, %s, 'RETURN', %s, %s, %s, %s)""",
                        (item["product_id"], item["barcode"], item["product_name"],
                         item["quantity"], quantity_after, refund_no, reason or "Customer return"),
                    )

            con.commit()
            messagebox.showinfo("Refund Completed", "Refund: {}\nAmount: ₹{:.2f}".format(refund_no, total))
            self.load_invoice()
            self.return_cart.clear()
            self.render_return_cart()
            self.reason.set("")
        except Exception as error:
            con.rollback()
            messagebox.showerror("Refund Failed", str(error))
        finally:
            con.close()


if __name__ == "__main__":
    root = Tk()
    Returns(root)
    root.mainloop()
