from tkinter import *
from tkinter import ttk, messagebox, filedialog
from datetime import date, timedelta
import csv

from tkcalendar import DateEntry

from db import connect_db
from modules.invoice import generate_invoice_pdf, open_pdf
from modules.theme import ROOT_BG, SURFACE, HEADER, PRIMARY, SUCCESS, DANGER, SECONDARY, TEXT


class Reports:

    def __init__(self, root):
        self.root = root
        self.root.title("Super Market Sales Reports")
        self.root.geometry("1350x700")
        self.root.configure(bg=ROOT_BG)
        self.root.resizable(False, False)

        title = Label(
            self.root,
            text="SALES REPORTS",
            bg="#2c3e50",
            fg="white",
            font=("Arial", 22, "bold"),
            pady=10,
        )
        title.pack(fill=X)

        filter_frame = Frame(self.root, bg="white", bd=2, relief=RIDGE)
        filter_frame.place(x=10, y=60, width=1330, height=90)

        Label(filter_frame, text="From", bg="white", font=("Arial", 11, "bold")).place(x=20, y=12)
        self.from_date = DateEntry(filter_frame, date_pattern="yyyy-mm-dd", width=12)
        self.from_date.set_date(date.today() - timedelta(days=30))
        self.from_date.place(x=20, y=42)

        Label(filter_frame, text="To", bg="white", font=("Arial", 11, "bold")).place(x=180, y=12)
        self.to_date = DateEntry(filter_frame, date_pattern="yyyy-mm-dd", width=12)
        self.to_date.set_date(date.today())
        self.to_date.place(x=180, y=42)

        Label(filter_frame, text="Payment", bg="white", font=("Arial", 11, "bold")).place(x=340, y=12)
        self.payment_method = StringVar(value="All")
        ttk.Combobox(
            filter_frame,
            textvariable=self.payment_method,
            values=("All", "Cash", "Card", "UPI"),
            state="readonly",
            width=12,
        ).place(x=340, y=42)

        Label(filter_frame, text="Invoice", bg="white", font=("Arial", 11, "bold")).place(x=500, y=12)
        self.invoice_search = StringVar()
        Entry(filter_frame, textvariable=self.invoice_search, width=24, font=("Arial", 11)).place(x=500, y=42)

        Button(
            filter_frame,
            text="GENERATE",
            command=self.generate_report,
            bg="#2980b9",
            fg="white",
            font=("Arial", 11, "bold"),
            width=12,
        ).place(x=700, y=38)

        Button(
            filter_frame,
            text="EXPORT CSV",
            command=self.export_csv,
            bg="#27ae60",
            fg="white",
            font=("Arial", 11, "bold"),
            width=12,
        ).place(x=840, y=38)

        cards = Frame(self.root, bg="#ecf0f1")
        cards.place(x=10, y=160, width=1330, height=110)
        self.sales_card = self.create_card(cards, "Sales", "₹0.00", "#27ae60", 0)
        self.invoice_card = self.create_card(cards, "Invoices", "0", "#3498db", 1)
        self.gst_card = self.create_card(cards, "GST Collected", "₹0.00", "#9b59b6", 2)
        self.discount_card = self.create_card(cards, "Discounts", "₹0.00", "#e67e22", 3)
        self.refund_card = self.create_card(cards, "Refunds", "₹0.00", "#c0392b", 4)

        left = Frame(self.root, bg="white", bd=2, relief=RIDGE)
        left.place(x=10, y=280, width=930, height=410)

        Label(left, text="INVOICE HISTORY", bg="#34495e", fg="white",
              font=("Arial", 15, "bold"), pady=5).pack(fill=X)

        table_frame = Frame(left)
        table_frame.pack(fill=BOTH, expand=True, padx=10, pady=10)
        scroll_y = Scrollbar(table_frame, orient=VERTICAL)
        scroll_x = Scrollbar(table_frame, orient=HORIZONTAL)

        self.invoice_table = ttk.Treeview(
            table_frame,
            columns=("id", "invoice", "date", "customer", "subtotal", "gst", "discount", "total", "paid", "method"),
            show="headings",
            yscrollcommand=scroll_y.set,
            xscrollcommand=scroll_x.set,
        )
        scroll_y.pack(side=RIGHT, fill=Y)
        scroll_x.pack(side=BOTTOM, fill=X)
        scroll_y.config(command=self.invoice_table.yview)
        scroll_x.config(command=self.invoice_table.xview)

        columns = (
            ("id", "ID", 0), ("invoice", "Invoice", 150), ("date", "Date", 130),
            ("customer", "Customer", 150), ("subtotal", "Subtotal", 100),
            ("gst", "GST", 90), ("discount", "Discount", 90),
            ("total", "Total", 100), ("paid", "Paid", 100),
            ("method", "Payment", 90),
        )
        for column, text, width in columns:
            self.invoice_table.heading(column, text=text)
            self.invoice_table.column(column, width=width, stretch=(width != 0))
        self.invoice_table.pack(fill=BOTH, expand=True)
        self.invoice_table.bind("<Double-1>", lambda event: self.show_invoice_details())

        right = Frame(self.root, bg="white", bd=2, relief=RIDGE)
        right.place(x=950, y=280, width=390, height=410)

        Label(right, text="TOP PRODUCTS", bg="#34495e", fg="white",
              font=("Arial", 15, "bold"), pady=5).pack(fill=X)

        top_frame = Frame(right)
        top_frame.pack(fill=BOTH, expand=True, padx=10, pady=10)
        top_scroll = Scrollbar(top_frame, orient=VERTICAL)
        self.top_table = ttk.Treeview(
            top_frame,
            columns=("product", "quantity", "sales"),
            show="headings",
            yscrollcommand=top_scroll.set,
        )
        top_scroll.pack(side=RIGHT, fill=Y)
        top_scroll.config(command=self.top_table.yview)
        self.top_table.heading("product", text="Product")
        self.top_table.heading("quantity", text="Qty Sold")
        self.top_table.heading("sales", text="Sales")
        self.top_table.column("product", width=180)
        self.top_table.column("quantity", width=80)
        self.top_table.column("sales", width=100)
        self.top_table.pack(fill=BOTH, expand=True)

        self.report_rows = []
        self.generate_report()

    def create_card(self, parent, title, value, color, column):
        card = Frame(parent, bg=color, width=240, height=90)
        card.grid(row=0, column=column, padx=12)
        card.grid_propagate(False)
        Label(card, text=title, bg=color, fg="white",
              font=("Arial", 13, "bold")).pack(pady=10)
        value_label = Label(card, text=value, bg=color, fg="white",
                            font=("Arial", 20, "bold"))
        value_label.pack()
        return value_label

    def generate_report(self):
        from_value = self.from_date.get()
        to_value = self.to_date.get()

        if from_value > to_value:
            messagebox.showerror("Date Error", "The From date cannot be after the To date.")
            return

        for item in self.invoice_table.get_children():
            self.invoice_table.delete(item)
        for item in self.top_table.get_children():
            self.top_table.delete(item)

        con = connect_db()
        if con is None:
            return

        try:
            cur = con.cursor()
            conditions = ["DATE(s.created_at) BETWEEN %s AND %s"]
            parameters = [from_value, to_value]

            payment = self.payment_method.get()
            if payment != "All":
                conditions.append("s.payment_method=%s")
                parameters.append(payment)

            invoice = self.invoice_search.get().strip()
            if invoice:
                conditions.append("s.invoice_no LIKE %s")
                parameters.append("%{}%".format(invoice))

            where_clause = " AND ".join(conditions)

            cur.execute(
                """SELECT s.id, s.invoice_no, s.created_at,
                          COALESCE(c.customer_name, 'Walk-in Customer'),
                          s.subtotal, s.tax_amount, s.discount,
                          s.total_amount, s.paid_amount, s.payment_method
                   FROM sales s
                   LEFT JOIN customers c ON c.id=s.customer_id
                   WHERE {}
                   ORDER BY s.created_at DESC""".format(where_clause),
                tuple(parameters),
            )

            rows = cur.fetchall()
            self.report_rows = rows

            total_sales = sum((row[7] for row in rows), 0)
            total_gst = sum((row[5] for row in rows), 0)
            total_discount = sum((row[6] for row in rows), 0)

            cur.execute(
                """SELECT COALESCE(SUM(r.refund_amount), 0)
                   FROM refunds r
                   JOIN sales s ON s.id=r.sale_id
                   WHERE DATE(r.created_at) BETWEEN %s AND %s""",
                (from_value, to_value),
            )
            refund_row = cur.fetchone()
            total_refunds = refund_row[0] if refund_row else 0

            self.sales_card.config(text="₹{:.2f}".format(total_sales))
            self.invoice_card.config(text=str(len(rows)))
            self.gst_card.config(text="₹{:.2f}".format(total_gst))
            self.discount_card.config(text="₹{:.2f}".format(total_discount))
            self.refund_card.config(text="₹{:.2f}".format(total_refunds))

            for row in rows:
                created = row[2]
                date_text = created.strftime("%d-%m-%Y %H:%M") if hasattr(created, "strftime") else str(created)
                self.invoice_table.insert("", END, values=(
                    row[0], row[1], date_text, row[3], "{:.2f}".format(row[4]),
                    "{:.2f}".format(row[5]), "{:.2f}".format(row[6]),
                    "{:.2f}".format(row[7]), "{:.2f}".format(row[8]), row[9],
                ))

            cur.execute(
                """SELECT si.product_name,
                          SUM(si.quantity) AS quantity_sold,
                          SUM(si.line_total) AS sales_amount
                   FROM sale_items si
                   JOIN sales s ON s.id=si.sale_id
                   WHERE {}
                   GROUP BY si.product_name
                   ORDER BY quantity_sold DESC, sales_amount DESC
                   LIMIT 10""".format(where_clause),
                tuple(parameters),
            )

            for product_name, quantity, sales_amount in cur.fetchall():
                self.top_table.insert("", END, values=(
                    product_name,
                    quantity,
                    "₹{:.2f}".format(sales_amount),
                ))
        except Exception as error:
            messagebox.showerror("Report Error", str(error))
        finally:
            con.close()

    def export_csv(self):
        if not self.report_rows:
            messagebox.showinfo("Export", "No report data to export.")
            return

        filename = filedialog.asksaveasfilename(
            title="Export Sales Report",
            defaultextension=".csv",
            filetypes=(("CSV Files", "*.csv"),),
            initialfile="sales_report_{}.csv".format(date.today().strftime("%Y%m%d")),
        )
        if not filename:
            return

        try:
            with open(filename, "w", newline="", encoding="utf-8") as csv_file:
                writer = csv.writer(csv_file)
                writer.writerow((
                    "Invoice", "Date", "Customer", "Subtotal", "GST",
                    "Discount", "Total", "Paid", "Payment Method",
                ))
                for row in self.report_rows:
                    created = row[2]
                    date_text = created.strftime("%d-%m-%Y %H:%M") if hasattr(created, "strftime") else str(created)
                    writer.writerow((
                        row[1], date_text, row[3], row[4], row[5],
                        row[6], row[7], row[8], row[9],
                    ))
            messagebox.showinfo("Export Successful", "Report saved to:\n{}".format(filename))
        except Exception as error:
            messagebox.showerror("Export Failed", str(error))

    def show_invoice_details(self):
        selection = self.invoice_table.selection()
        if not selection:
            messagebox.showerror("Error", "Select an invoice first.")
            return

        values = self.invoice_table.item(selection[0], "values")
        sale_id = int(values[0])

        con = connect_db()
        if con is None:
            return

        try:
            cur = con.cursor()
            cur.execute(
                """SELECT barcode, product_name, quantity, unit_price,
                          gst_percent, line_total
                   FROM sale_items WHERE sale_id=%s""",
                (sale_id,),
            )
            items = cur.fetchall()
        except Exception as error:
            messagebox.showerror("Database Error", str(error))
            return
        finally:
            con.close()

        detail = Toplevel(self.root)
        detail.title("Invoice Details - {}".format(values[1]))
        detail.geometry("800x450")

        Label(detail, text="Invoice {}".format(values[1]), bg="#34495e", fg="white",
              font=("Arial", 16, "bold"), pady=8).pack(fill=X)

        table_frame = Frame(detail)
        table_frame.pack(fill=BOTH, expand=True, padx=10, pady=10)
        scroll = Scrollbar(table_frame, orient=VERTICAL)
        table = ttk.Treeview(
            table_frame,
            columns=("barcode", "product", "qty", "price", "gst", "total"),
            show="headings",
            yscrollcommand=scroll.set,
        )
        scroll.pack(side=RIGHT, fill=Y)
        scroll.config(command=table.yview)
        for column, text, width in (
            ("barcode", "Barcode", 120), ("product", "Product", 260),
            ("qty", "Qty", 70), ("price", "Price", 100),
            ("gst", "GST %", 80), ("total", "Line Total", 120),
        ):
            table.heading(column, text=text)
            table.column(column, width=width)

        for row in items:
            table.insert("", END, values=(
                row[0] or "", row[1], row[2], "{:.2f}".format(row[3]),
                "{:.2f}".format(row[4]), "{:.2f}".format(row[5]),
            ))
        table.pack(fill=BOTH, expand=True)

        Button(
            detail,
            text="DOWNLOAD PDF",
            command=lambda: self.download_invoice_pdf(sale_id, values),
            bg="#27ae60",
            fg="white",
            font=("Arial", 11, "bold"),
            width=20,
        ).pack(pady=10)

    def download_invoice_pdf(self, sale_id, table_values):
        filename = filedialog.asksaveasfilename(
            title="Save Invoice PDF",
            defaultextension=".pdf",
            filetypes=(("PDF Files", "*.pdf"),),
            initialfile="{}.pdf".format(table_values[1]),
        )
        if not filename:
            return

        con = connect_db()
        if con is None:
            return

        try:
            cur = con.cursor()
            cur.execute(
                """SELECT s.invoice_no, s.created_at,
                          COALESCE(c.customer_name, 'Walk-in Customer'),
                          s.subtotal, s.tax_amount, s.discount,
                          s.total_amount, s.paid_amount, s.payment_method
                   FROM sales s
                   LEFT JOIN customers c ON c.id=s.customer_id
                   WHERE s.id=%s""",
                (sale_id,),
            )
            sale = cur.fetchone()
            if sale is None:
                messagebox.showerror("Error", "Invoice could not be found.")
                return

            cur.execute(
                """SELECT barcode, product_name, quantity, unit_price,
                          gst_percent, line_total
                   FROM sale_items WHERE sale_id=%s""",
                (sale_id,),
            )
            item_rows = cur.fetchall()

            cur.execute("SELECT setting_key, setting_value FROM shop_settings")
            shop = dict(cur.fetchall())

            items = [
                {
                    "barcode": row[0],
                    "product_name": row[1],
                    "quantity": row[2],
                    "unit_price": row[3],
                    "gst_percent": row[4],
                    "line_total": row[5],
                }
                for row in item_rows
            ]

            pdf_path = generate_invoice_pdf(
                filename,
                {
                    "invoice_no": sale[0],
                    "created_at": sale[1],
                    "customer_name": sale[2],
                    "subtotal": sale[3],
                    "tax_amount": sale[4],
                    "discount": sale[5],
                    "total_amount": sale[6],
                    "paid_amount": sale[7],
                    "payment_method": sale[8],
                    "shop": shop,
                    "items": items,
                },
            )
            open_pdf(pdf_path)
            messagebox.showinfo("PDF Created", "Invoice saved to:\n{}".format(pdf_path))
        except Exception as error:
            messagebox.showerror("PDF Error", str(error))
        finally:
            con.close()


if __name__ == "__main__":
    root = Tk()
    Reports(root)
    root.mainloop()
