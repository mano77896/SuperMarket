import unittest
from decimal import Decimal
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from modules.db import connect_db, hash_password, verify_password
from modules.billing import money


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
            "sales", "sale_items", "shop_settings",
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


if __name__ == "__main__":
    unittest.main()
