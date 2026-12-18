import unittest
from decimal import Decimal
from pathlib import Path
import tempfile
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from modules.db import connect_db, hash_password, verify_password
from modules.billing import money, cart_pricing_changed
from modules.invoice import generate_invoice_pdf
from modules.returns import refundable_quantity, refund_line_amount
from modules.purchase import money as purchase_money, purchase_line_total, outstanding_amount as purchase_outstanding
from modules.purchase_reports import outstanding_amount as supplier_outstanding, validate_purchase_payment
from modules.barcode import normalize_barcode, is_valid_barcode, barcode_matches
from modules.backup import database_settings, find_mysql_tool


class PasswordTests(unittest.TestCase):

    def test_password_hash_verifies_correct_password(self):
        encoded = hash_password("test-password")
        self.assertTrue(verify_password("test-password", encoded))

    def test_password_hash_rejects_wrong_password(self):
        encoded = hash_password("test-password")
        self.assertFalse(verify_password("wrong-password", encoded))

    def test_malformed_password_hash_is_rejected(self):
        self.assertFalse(verify_password("test-password", "invalid"))
        self.assertFalse(verify_password("test-password", None))


class BillingCalculationTests(unittest.TestCase):

    def test_money_rounds_to_two_decimal_places(self):
        self.assertEqual(money("12.345"), Decimal("12.35"))

    def test_cart_pricing_change_detects_price_and_gst_updates(self):
        product = {"price": Decimal("10.00"), "gst": Decimal("5.00")}

        self.assertFalse(cart_pricing_changed(product, Decimal("10.00"), Decimal("5.00")))
        self.assertTrue(cart_pricing_changed(product, Decimal("12.00"), Decimal("5.00")))
        self.assertTrue(cart_pricing_changed(product, Decimal("10.00"), Decimal("12.00")))


class InvoicePdfTests(unittest.TestCase):

    def test_invoice_pdf_is_created(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "invoice.pdf"
            pdf_path = generate_invoice_pdf(output, {
                "invoice_no": "INV-TEST-001",
                "customer_name": "Walk-in Customer",
                "payment_method": "Cash",
                "subtotal": Decimal("100.00"),
                "tax_amount": Decimal("18.00"),
                "discount": Decimal("0.00"),
                "total_amount": Decimal("118.00"),
                "paid_amount": Decimal("120.00"),
                "shop": {
                    "shop_name": "Test Market",
                    "shop_address": "Test Address",
                    "shop_phone": "1234567890",
                    "shop_gst": "TESTGST",
                },
                "items": [{
                    "barcode": "123",
                    "product_name": "Test Product",
                    "quantity": 1,
                    "unit_price": Decimal("100.00"),
                    "gst_percent": Decimal("18.00"),
                    "line_total": Decimal("118.00"),
                }],
            })

            generated = Path(pdf_path)
            self.assertTrue(generated.exists())
            self.assertGreater(generated.stat().st_size, 100)


class DatabaseTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.connection = connect_db()

    @classmethod
    def tearDownClass(cls):
        if cls.connection is not None:
            cls.connection.close()

    def test_database_connection_succeeds(self):
        self.assertIsNotNone(self.connection)

    def test_required_tables_exist(self):
        if self.connection is None:
            self.skipTest("Database is unavailable")

        cursor = self.connection.cursor()
        cursor.execute("SHOW TABLES")
        tables = {row[0] for row in cursor.fetchall()}
        cursor.close()

        required = {
            "users", "customers", "suppliers", "products",
            "sales", "sale_items", "refunds", "refund_items",
            "purchases", "purchase_items", "supplier_payments", "stock_movements", "shop_settings",
        }
        self.assertTrue(required.issubset(tables), required - tables)

    def test_required_product_columns_exist(self):
        if self.connection is None:
            self.skipTest("Database is unavailable")

        cursor = self.connection.cursor()
        cursor.execute("SHOW COLUMNS FROM products")
        columns = {row[0] for row in cursor.fetchall()}
        cursor.close()

        required = {
            "id", "barcode", "product_name", "selling_price",
            "gst", "quantity", "status",
        }
        self.assertTrue(required.issubset(columns), required - columns)

    def test_latest_invoice_items_can_be_loaded(self):
        if self.connection is None:
            self.skipTest("Database is unavailable")

        cursor = self.connection.cursor()
        cursor.execute("SELECT id FROM sales ORDER BY id DESC LIMIT 1")
        sale = cursor.fetchone()
        if sale is None:
            cursor.close()
            self.skipTest("No sales available")

        cursor.execute(
            """SELECT si.id, si.product_name,
                      COALESCE(SUM(ri.quantity), 0)
               FROM sale_items si
               LEFT JOIN refund_items ri ON ri.sale_item_id=si.id
               WHERE si.sale_id=%s
               GROUP BY si.id, si.product_name
               ORDER BY si.id""",
            (sale[0],),
        )
        rows = cursor.fetchall()
        cursor.close()
        self.assertGreaterEqual(len(rows), 1)


class InvoiceTests(unittest.TestCase):

    def test_generate_invoice_pdf_creates_file(self):
        # Assuming you have a way to create an invoice and get its ID
        invoice_id = 1  # Replace with a real invoice ID or creation method
        with tempfile.TemporaryDirectory() as tmpdirname:
            pdf_path = generate_invoice_pdf(invoice_id, output_dir=tmpdirname)

            self.assertTrue(Path(pdf_path).exists())
            self.assertTrue(Path(pdf_path).name.endswith(".pdf"))


class ReturnsCalculationTests(unittest.TestCase):

    def test_refundable_quantity_excludes_previous_returns(self):
        self.assertEqual(refundable_quantity(5, 2), 3)
        self.assertEqual(refundable_quantity(2, 5), 0)

    def test_refund_line_amount_includes_gst(self):
        self.assertEqual(refund_line_amount(2, Decimal("50.00"), Decimal("18")), Decimal("118.00"))


class PurchaseCalculationTests(unittest.TestCase):

    def test_purchase_line_total_includes_gst(self):
        line_total, subtotal, gst = purchase_line_total(3, Decimal("50.00"), Decimal("18"))
        self.assertEqual(subtotal, Decimal("150.00"))
        self.assertEqual(gst, Decimal("27.00"))
        self.assertEqual(line_total, Decimal("177.00"))

    def test_purchase_money_rounds(self):
        self.assertEqual(purchase_money("12.345"), Decimal("12.35"))

    def test_outstanding_amount_never_becomes_negative(self):
        self.assertEqual(purchase_outstanding("177.00", "50.00"), Decimal("127.00"))
        self.assertEqual(purchase_outstanding("177.00", "200.00"), Decimal("0"))
        self.assertEqual(supplier_outstanding("177.00", "50.00"), Decimal("127.00"))

    def test_supplier_payment_requires_a_purchase_allocation(self):
        with self.assertRaisesRegex(ValueError, "allocated to a purchase"):
            validate_purchase_payment(None, Decimal("25.00"), Decimal("100.00"), Decimal("0.00"))

    def test_supplier_payment_must_fit_purchase_balance(self):
        balance = validate_purchase_payment(1, Decimal("25.00"), Decimal("100.00"), Decimal("40.00"))
        self.assertEqual(balance, Decimal("60.00"))

        with self.assertRaisesRegex(ValueError, "exceeds the outstanding balance"):
            validate_purchase_payment(1, Decimal("60.01"), Decimal("100.00"), Decimal("40.00"))


class BarcodeTests(unittest.TestCase):

    def test_normalize_barcode_removes_whitespace(self):
        self.assertEqual(normalize_barcode(" 123 456 "), "123456")

    def test_is_valid_barcode_accepts_common_formats(self):
        self.assertTrue(is_valid_barcode("8901234567890"))
        self.assertTrue(is_valid_barcode("ABC123"))
        self.assertFalse(is_valid_barcode("ABC@123"))

    def test_barcode_matches_normalized_values(self):
        self.assertTrue(barcode_matches(" 123456 ", "123456"))


class BackupTests(unittest.TestCase):

    def test_database_settings_include_required_fields(self):
        settings = database_settings()
        self.assertIn("host", settings)
        self.assertIn("database", settings)
        self.assertIn("user", settings)

    def test_mysql_tool_discovery_is_optional(self):
        result = find_mysql_tool("definitely_missing_mysql_tool")
        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
