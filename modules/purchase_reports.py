from tkinter import *
from tkinter import ttk, messagebox, filedialog
from datetime import date, timedelta
import csv
import uuid
from decimal import Decimal, InvalidOperation

from tkcalendar import DateEntry
from db import connect_db
from modules.theme import ROOT_BG, SURFACE, HEADER, PRIMARY, SUCCESS, DANGER, SECONDARY, TEXT


class PurchaseReports:

    def __init__(self, root):
        self.root = root
        self.root.title("Super Market Purchase Reports")
        self.root.geometry("1350x700")
        self.root.configure(bg=ROOT_BG)
        self.root.resizable(False, False)

        Label(self.root, text="PURCHASE REPORTS & SUPPLIER SETTLEMENT",
              bg="#2c3e50", fg="white", font=("Arial", 22, "bold"), pady=10).pack(fill=X)

        filters = Frame(self.root, bg="white", bd=2, relief=RIDGE)
        filters.place(x=10, y=60, width=1330, height=90)

        Label(filters, text="From", bg="white", font=("Arial", 11, "bold")).place(x=20, y=12)
        self.from_date = DateEntry(filters, date_pattern="yyyy-mm-dd", width=12)
        self.from_date.set_date(date.today() - timedelta(days=30))
        self.from_date.place(x=20, y=42)

        Label(filters, text="To", bg="white", font=("Arial", 11, "bold")).place(x=180, y=12)
        self.to_date = DateEntry(filters, date_pattern="yyyy-mm-dd", width=12)
        self.to_date.set_date(date.today())
        self.to_date.place(x=180, y=42)

        Label(filters, text="Supplier", bg="white", font=("Arial", 11, "bold")).place(x=340, y=12)
        self.supplier_name = StringVar(value="All")
        self.supplier_combo = ttk.Combobox(filters, textvariable=self.supplier_name,
                                           state="readonly", width=24)
        self.supplier_combo.place(x=340, y=42)

        Label(filters, text="Purchase", bg="white", font=("Arial", 11, "bold")).place(x=550, y=12)
        self.purchase_search = StringVar()
        Entry(filters, textvariable=self.purchase_search, width=22, font=("Arial", 11)).place(x=550, y=42)

        Button(filters, text="GENERATE", command=self.generate_report, bg="#2980b9", fg="white",
               font=("Arial", 11, "bold"), width=12).place(x=770, y=38)
        Button(filters, text="EXPORT CSV", command=self.export_csv, bg="#27ae60", fg="white",
               font=("Arial", 11, "bold"), width=12).place(x=910, y=38)

        cards = Frame(self.root, bg="#ecf0f1")
        cards.place(x=10, y=160, width=1330, height=100)
        self.purchase_card = self.create_card(cards, "Purchases", "₹0.00", "#2980b9", 0)
        self.gst_card = self.create_card(cards, "GST", "₹0.00", "#9b59b6", 1)
        self.paid_card = self.create_card(cards, "Paid", "₹0.00", "#27ae60", 2)
        self.balance_card = self.create_card(cards, "Balance", "₹0.00", "#c0392b", 3)

        left = Frame(self.root, bg="white", bd=2, relief=RIDGE)
        left.place(x=10, y=270, width=930, height=420)
        Label(left, text="PURCHASE HISTORY", bg="#34495e", fg="white",
              font=("Arial", 15, "bold"), pady=5).pack(fill=X)

        table_frame = Frame(left)
        table_frame.pack(fill=BOTH, expand=True, padx=10, pady=10)
        yscroll = Scrollbar(table_frame, orient=VERTICAL)
        xscroll = Scrollbar(table_frame, orient=HORIZONTAL)
        self.purchase_table = ttk.Treeview(
            table_frame,
            columns=("id", "purchase", "date", "supplier", "subtotal", "gst", "discount", "total", "paid", "balance", "method"),
            show="headings", yscrollcommand=yscroll.set, xscrollcommand=xscroll.set,
        )
        yscroll.pack(side=RIGHT, fill=Y)
        xscroll.pack(side=BOTTOM, fill=X)
        yscroll.config(command=self.purchase_table.yview)
        xscroll.config(command=self.purchase_table.xview)
        for column, text, width in (
            ("id", "ID", 0), ("purchase", "Purchase", 150), ("date", "Date", 130),
            ("supplier", "Supplier", 150), ("subtotal", "Subtotal", 100),
            ("gst", "GST", 90), ("discount", "Discount", 90), ("total", "Total", 100),
            ("paid", "Paid", 100), ("balance", "Balance", 100), ("method", "Method", 90),
        ):
            self.purchase_table.heading(column, text=text)
            self.purchase_table.column(column, width=width, stretch=(width != 0))
        self.purchase_table.pack(fill=BOTH, expand=True)
        self.purchase_table.bind("<Double-1>", lambda event: self.show_purchase_details())

        right = Frame(self.root, bg="white", bd=2, relief=RIDGE)
        right.place(x=950, y=270, width=390, height=420)
        Label(right, text="SUPPLIER PAYMENT", bg="#34495e", fg="white",
              font=("Arial", 15, "bold"), pady=5).pack(fill=X)

        Label(right, text="Supplier", bg="white", font=("Arial", 11, "bold")).place(x=20, y=60)
        self.payment_supplier = StringVar()
        self.payment_supplier_combo = ttk.Combobox(right, textvariable=self.payment_supplier,
                                                   state="readonly", width=28)
        self.payment_supplier_combo.place(x=20, y=85)

        Label(right, text="Amount", bg="white", font=("Arial", 11, "bold")).place(x=20, y=125)
        self.payment_amount = StringVar()
        Entry(right, textvariable=self.payment_amount, font=("Arial", 11), width=20).place(x=20, y=150)

        Label(right, text="Method", bg="white", font=("Arial", 11, "bold")).place(x=210, y=125)
        self.payment_method = StringVar(value="Cash")
        ttk.Combobox(right, textvariable=self.payment_method, values=("Cash", "Card", "UPI"),
                     state="readonly", width=12).place(x=210, y=150)

        Label(right, text="Note", bg="white", font=("Arial", 11, "bold")).place(x=20, y=190)
        self.payment_note = StringVar()
        Entry(right, textvariable=self.payment_note, font=("Arial", 11), width=38).place(x=20, y=215)

        Button(right, text="RECORD PAYMENT", command=self.record_payment, bg="#27ae60", fg="white",
               font=("Arial", 12, "bold"), width=20).place(x=75, y=270)

        self.report_rows = []
        self.suppliers = {}
        self.load_suppliers()
        self.generate_report()

    def create_card(self, parent, title, value, color, column):
        card = Frame(parent, bg=color, width=300, height=90)
        card.grid(row=0, column=column, padx=12)
        card.grid_propagate(False)
        Label(card, text=title, bg=color, fg="white", font=("Arial", 13, "bold")).pack(pady=10)
        value_label = Label(card, text=value, bg=color, fg="white", font=("Arial", 20, "bold"))
        value_label.pack()
        return value_label

    def load_suppliers(self):
        names = ["All"]
        payment_names = []
        con = connect_db()
        if con is not None:
            try:
                cur = con.cursor()
                cur.execute("SELECT id, supplier_name, company_name FROM suppliers ORDER BY supplier_name")
                for supplier_id, name, company in cur.fetchall():
                    display = name if not company else "{} - {}".format(name, company)
                    names.append(display)
                    payment_names.append(display)
                    self.suppliers[display] = supplier_id
            finally:
                con.close()
        self.supplier_combo.config(values=names)
        self.payment_supplier_combo.config(values=payment_names)

    def generate_report(self):
        from_value = self.from_date.get()
        to_value = self.to_date.get()
        if from_value > to_value:
            messagebox.showerror("Date Error", "The From date cannot be after the To date.")
            return

        for item in self.purchase_table.get_children():
            self.purchase_table.delete(item)

        con = connect_db()
        if con is None:
            return
        try:
            cur = con.cursor()
            conditions = ["DATE(p.created_at) BETWEEN %s AND %s"]
            parameters = [from_value, to_value]

            supplier = self.supplier_name.get()
            if supplier != "All" and supplier in self.suppliers:
                conditions.append("p.supplier_id=%s")
                parameters.append(self.suppliers[supplier])

            purchase = self.purchase_search.get().strip()
            if purchase:
                conditions.append("p.purchase_no LIKE %s")
                parameters.append("%{}%".format(purchase))

            where_clause = " AND ".join(conditions)
            cur.execute(
                """SELECT p.id, p.purchase_no, p.created_at,
                          COALESCE(s.supplier_name, 'Unknown Supplier'),
                          p.subtotal, p.tax_amount, p.discount, p.total_amount,
                          p.paid_amount, p.payment_method
                   FROM purchases p
                   LEFT JOIN suppliers s ON s.id=p.supplier_id
                   WHERE {} ORDER BY p.created_at DESC""".format(where_clause),
                tuple(parameters),
            )
            rows = cur.fetchall()
            self.report_rows = rows

            total_purchases = sum((Decimal(str(row[7])) for row in rows), Decimal("0"))
            total_gst = sum((Decimal(str(row[5])) for row in rows), Decimal("0"))
            total_paid = sum((Decimal(str(row[8])) for row in rows), Decimal("0"))

            balance = total_purchases - total_paid

            self.purchase_card.config(text="₹{:.2f}".format(total_purchases))
            self.gst_card.config(text="₹{:.2f}".format(total_gst))
            self.paid_card.config(text="₹{:.2f}".format(total_paid))
            self.balance_card.config(text="₹{:.2f}".format(max(balance, Decimal("0"))))

            for row in rows:
                created = row[2]
                date_text = created.strftime("%d-%m-%Y %H:%M") if hasattr(created, "strftime") else str(created)
                balance_row = Decimal(str(row[7])) - Decimal(str(row[8]))
                self.purchase_table.insert("", END, values=(
                    row[0], row[1], date_text, row[3], "{:.2f}".format(row[4]),
                    "{:.2f}".format(row[5]), "{:.2f}".format(row[6]),
                    "{:.2f}".format(row[7]), "{:.2f}".format(row[8]),
                    "{:.2f}".format(max(balance_row, Decimal("0"))), row[9],
                ))
        except Exception as error:
            messagebox.showerror("Report Error", str(error))
        finally:
            con.close()

    def record_payment(self):
        supplier = self.payment_supplier.get()
        supplier_id = self.suppliers.get(supplier)
        if supplier_id is None:
            messagebox.showerror("Error", "Select a supplier.")
            return
        try:
            amount = Decimal(self.payment_amount.get())
        except (InvalidOperation, ValueError):
            messagebox.showerror("Error", "Payment amount must be numeric.")
            return
        if not amount.is_finite() or amount <= 0:
            messagebox.showerror("Error", "Payment amount must be greater than zero.")
            return

        selection = self.purchase_table.selection()
        if not selection:
            messagebox.showerror("Purchase Required", "Select the purchase this payment should be allocated to.")
            return
        purchase_id = int(self.purchase_table.item(selection[0], "values")[0])

        payment_no = "PAY-{}-{}".format(uuid.uuid4().hex[:10].upper(), date.today().strftime("%Y%m%d"))
        con = connect_db()
        if con is None:
            return
        try:
            con.start_transaction()
            cur = con.cursor()

            if purchase_id:
                cur.execute(
                    "SELECT total_amount, paid_amount, supplier_id FROM purchases WHERE id=%s FOR UPDATE",
                    (purchase_id,),
                )
                purchase = cur.fetchone()
                if purchase is None:
                    raise RuntimeError("Selected purchase no longer exists.")
                if purchase[2] != supplier_id:
                    raise RuntimeError("The selected purchase belongs to a different supplier.")
                validate_purchase_payment(purchase_id, amount, purchase[0], purchase[1])

            cur.execute(
                """INSERT INTO supplier_payments
                   (payment_no, supplier_id, purchase_id, amount, payment_method, note)
                   VALUES (%s, %s, %s, %s, %s, %s)""",
                (payment_no, supplier_id, purchase_id, amount,
                 self.payment_method.get(), self.payment_note.get().strip() or None),
            )
            if purchase_id:
                cur.execute(
                    """UPDATE purchases SET paid_amount=paid_amount+%s
                       WHERE id=%s AND supplier_id=%s AND paid_amount+%s <= total_amount""",
                    (amount, purchase_id, supplier_id, amount),
                )
                if cur.rowcount != 1:
                    raise RuntimeError("Payment would exceed the purchase balance.")
            con.commit()
            messagebox.showinfo("Payment Recorded", "Payment: {}\nAmount: ₹{:.2f}".format(payment_no, amount))
            self.payment_amount.set("")
            self.payment_note.set("")
            self.generate_report()
        except Exception as error:
            con.rollback()
            messagebox.showerror("Payment Failed", str(error))
        finally:
            con.close()

    def show_purchase_details(self):
        selection = self.purchase_table.selection()
        if not selection:
            messagebox.showerror("Error", "Select a purchase first.")
            return
        purchase_id = int(self.purchase_table.item(selection[0], "values")[0])
        con = connect_db()
        if con is None:
            return
        try:
            cur = con.cursor()
            cur.execute(
                """SELECT barcode, product_name, quantity, unit_cost, gst_percent, line_total
                   FROM purchase_items WHERE purchase_id=%s""",
                (purchase_id,),
            )
            rows = cur.fetchall()
        except Exception as error:
            messagebox.showerror("Database Error", str(error))
            return
        finally:
            con.close()

        detail = Toplevel(self.root)
        detail.title("Purchase Details")
        detail.geometry("800x450")
        table_frame = Frame(detail)
        table_frame.pack(fill=BOTH, expand=True, padx=10, pady=10)
        table = ttk.Treeview(table_frame, columns=("barcode", "product", "qty", "cost", "gst", "total"), show="headings")
        for column, text, width in (
            ("barcode", "Barcode", 120), ("product", "Product", 260), ("qty", "Qty", 70),
            ("cost", "Cost", 100), ("gst", "GST %", 80), ("total", "Line Total", 120),
        ):
            table.heading(column, text=text)
            table.column(column, width=width)
        for row in rows:
            table.insert("", END, values=(row[0] or "", row[1], row[2], "{:.2f}".format(row[3]),
                                          "{:.2f}".format(row[4]), "{:.2f}".format(row[5])))
        table.pack(fill=BOTH, expand=True)

    def export_csv(self):
        if not self.report_rows:
            messagebox.showinfo("Export", "No purchase data to export.")
            return
        filename = filedialog.asksaveasfilename(title="Export Purchase Report",
                                               defaultextension=".csv",
                                               filetypes=(("CSV Files", "*.csv"),),
                                               initialfile="purchase_report_{}.csv".format(date.today().strftime("%Y%m%d")))
        if not filename:
            return
        try:
            with open(filename, "w", newline="", encoding="utf-8") as csv_file:
                writer = csv.writer(csv_file)
                writer.writerow(("Purchase", "Date", "Supplier", "Subtotal", "GST", "Discount", "Total", "Paid", "Payment Method"))
                for row in self.report_rows:
                    created = row[2]
                    date_text = created.strftime("%d-%m-%Y %H:%M") if hasattr(created, "strftime") else str(created)
                    writer.writerow((row[1], date_text, row[3], row[4], row[5], row[6], row[7], row[8], row[9]))
            messagebox.showinfo("Export Successful", "Report saved to:\n{}".format(filename))
        except Exception as error:
            messagebox.showerror("Export Failed", str(error))

def outstanding_amount(total, paid):
    balance = Decimal(str(total)) - Decimal(str(paid))
    return max(balance, Decimal("0")).quantize(Decimal("0.01"))


def validate_purchase_payment(purchase_id, amount, total, paid):
    if purchase_id is None:
        raise ValueError("A payment must be allocated to a purchase.")

    amount = Decimal(str(amount))
    if not amount.is_finite() or amount <= 0:
        raise ValueError("Payment amount must be greater than zero.")

    balance = outstanding_amount(total, paid)
    if amount > balance:
        raise ValueError("Payment amount exceeds the outstanding balance of ₹{:.2f}.".format(balance))
    return balance


if __name__ == "__main__":
    root = Tk()
    PurchaseReports(root)
    root.mainloop()
