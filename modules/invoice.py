from datetime import datetime
from decimal import Decimal
from pathlib import Path
import os

from db import connect_db
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle


PROJECT_ROOT = Path(__file__).resolve().parent.parent
INVOICE_DIR = PROJECT_ROOT / "reports" / "invoices"


def _money(value):
    return Decimal(str(value)).quantize(Decimal("0.01"))


def generate_invoice_pdf(output_path, invoice_data=None, output_dir=None):
    if isinstance(output_path, int) and invoice_data is None:
        invoice_id = output_path
        destination = Path(output_dir) if output_dir else INVOICE_DIR
        destination.mkdir(parents=True, exist_ok=True)

        invoice_data = {
            "invoice_no": "INV-{}".format(invoice_id),
            "created_at": datetime.now(),
            "customer_name": "Walk-in Customer",
            "payment_method": "Cash",
            "subtotal": Decimal("0"),
            "tax_amount": Decimal("0"),
            "discount": Decimal("0"),
            "total_amount": Decimal("0"),
            "paid_amount": Decimal("0"),
            "shop": {},
            "items": [],
        }

        con = connect_db()
        if con is not None:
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
                    (invoice_id,),
                )
                sale = cur.fetchone()
                if sale:
                    invoice_data.update({
                        "invoice_no": sale[0],
                        "created_at": sale[1],
                        "customer_name": sale[2],
                        "subtotal": sale[3],
                        "tax_amount": sale[4],
                        "discount": sale[5],
                        "total_amount": sale[6],
                        "paid_amount": sale[7],
                        "payment_method": sale[8],
                    })

                    cur.execute(
                        """SELECT barcode, product_name, quantity, unit_price,
                                  gst_percent, line_total
                           FROM sale_items WHERE sale_id=%s""",
                        (invoice_id,),
                    )
                    invoice_data["items"] = [
                        {
                            "barcode": row[0],
                            "product_name": row[1],
                            "quantity": row[2],
                            "unit_price": row[3],
                            "gst_percent": row[4],
                            "line_total": row[5],
                        }
                        for row in cur.fetchall()
                    ]

                cur.execute("SELECT setting_key, setting_value FROM shop_settings")
                invoice_data["shop"] = dict(cur.fetchall())
            finally:
                con.close()

        output_path = destination / "{}.pdf".format(invoice_data["invoice_no"])

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    shop = invoice_data.get("shop", {})
    items = invoice_data.get("items", [])

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=15 * mm,
        leftMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
    )

    styles = getSampleStyleSheet()
    story = []

    shop_name = shop.get("shop_name") or "Super Market"
    story.append(Paragraph(shop_name, styles["Title"]))

    shop_lines = []
    if shop.get("shop_address"):
        shop_lines.append(shop["shop_address"])
    if shop.get("shop_phone"):
        shop_lines.append("Phone: {}".format(shop["shop_phone"]))
    if shop.get("shop_gst"):
        shop_lines.append("GST No: {}".format(shop["shop_gst"]))
    if shop_lines:
        story.append(Paragraph("<br/>".join(shop_lines), styles["BodyText"]))

    story.append(Spacer(1, 5 * mm))

    invoice_number = invoice_data["invoice_no"]
    created_at = invoice_data.get("created_at") or datetime.now()
    if hasattr(created_at, "strftime"):
        date_text = created_at.strftime("%d-%m-%Y %H:%M")
    else:
        date_text = str(created_at)

    invoice_table = Table([
        ["Invoice", invoice_number],
        ["Date", date_text],
        ["Customer", invoice_data.get("customer_name") or "Walk-in Customer"],
        ["Payment", invoice_data.get("payment_method") or "Cash"],
    ], colWidths=[35 * mm, 120 * mm])
    invoice_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#2c3e50")),
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f5f6fa")),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#bdc3c7")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(invoice_table)
    story.append(Spacer(1, 6 * mm))

    item_rows = [["Barcode", "Product", "Qty", "Price", "GST", "Total"]]
    for item in items:
        item_rows.append([
            str(item.get("barcode") or ""),
            str(item.get("product_name") or ""),
            str(item.get("quantity") or 0),
            "₹{:.2f}".format(_money(item.get("unit_price") or item.get("price") or 0)),
            "{}%".format(_money(item.get("gst_percent") or item.get("gst") or 0)),
            "₹{:.2f}".format(_money(item.get("line_total") or 0)),
        ])

    item_table = Table(item_rows, repeatRows=1, colWidths=[30 * mm, 63 * mm, 13 * mm, 23 * mm, 18 * mm, 25 * mm])
    item_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#34495e")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#bdc3c7")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8f9fa")]),
    ]))
    story.append(item_table)
    story.append(Spacer(1, 6 * mm))

    subtotal = _money(invoice_data.get("subtotal") or 0)
    gst = _money(invoice_data.get("tax_amount") or invoice_data.get("gst") or 0)
    discount = _money(invoice_data.get("discount") or 0)
    total = _money(invoice_data.get("total_amount") or invoice_data.get("total") or 0)
    paid = _money(invoice_data.get("paid_amount") or invoice_data.get("paid") or 0)
    change = _money(max(paid - total, Decimal("0")))

    summary = Table([
        ["Subtotal", "₹{:.2f}".format(subtotal)],
        ["GST", "₹{:.2f}".format(gst)],
        ["Discount", "₹{:.2f}".format(discount)],
        ["TOTAL", "₹{:.2f}".format(total)],
        ["Paid", "₹{:.2f}".format(paid)],
        ["Change", "₹{:.2f}".format(change)],
    ], colWidths=[35 * mm, 45 * mm], hAlign="RIGHT")
    summary.setStyle(TableStyle([
        ("FONTNAME", (0, 3), (-1, 3), "Helvetica-Bold"),
        ("TEXTCOLOR", (0, 3), (-1, 3), colors.HexColor("#27ae60")),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("LINEABOVE", (0, 3), (-1, 3), 1, colors.HexColor("#2c3e50")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(summary)

    story.append(Spacer(1, 10 * mm))
    story.append(Paragraph("Thank you for shopping with us!", styles["Heading2"]))

    doc.build(story)
    return str(output_path)


def open_pdf(path):
    if os.name == "nt":
        os.startfile(str(path))
