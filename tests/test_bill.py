import unittest
from decimal import Decimal

from bill import Bill
from product import Product


class BillTests(unittest.TestCase):
    def setUp(self):
        self.bill = Bill(Decimal("18"))
        self.bill.add_product(Product("Notebook", "50", 3))
        self.bill.add_product(Product("Pen", "10", 2))

    def test_add_multiple_products(self):
        self.assertEqual(len(self.bill.products), 2)

    def test_subtotal(self):
        self.assertEqual(self.bill.calculate_subtotal(), Decimal("170.00"))

    def test_tax(self):
        self.assertEqual(self.bill.calculate_tax(), Decimal("30.60"))

    def test_grand_total(self):
        self.assertEqual(self.bill.calculate_grand_total(), Decimal("200.60"))

    def test_invalid_tax_rate(self):
        for tax_rate in (-1, "abc"):
            with self.subTest(tax_rate=tax_rate), self.assertRaises(ValueError):
                Bill(tax_rate)

    def test_empty_bill(self):
        bill = Bill()
        self.assertEqual(bill.calculate_subtotal(), Decimal("0.00"))
        self.assertEqual(bill.calculate_tax(), Decimal("0.00"))
        self.assertEqual(bill.calculate_grand_total(), Decimal("0.00"))

    def test_rounding(self):
        bill = Bill("5")
        bill.add_product(Product("Item", "10.005", 1))
        self.assertEqual(bill.calculate_subtotal(), Decimal("10.01"))
        self.assertEqual(bill.calculate_tax(), Decimal("0.50"))

    def test_percentage_and_fixed_discounts(self):
        percentage = Bill("18", discount_type="percentage", discount_value="10")
        percentage.add_product(Product("Item", "100", 1))
        self.assertEqual(percentage.calculate_discount(), Decimal("10.00"))
        self.assertEqual(percentage.calculate_taxable_amount(), Decimal("90.00"))
        self.assertEqual(percentage.calculate_tax(), Decimal("16.20"))
        self.assertEqual(percentage.calculate_grand_total(), Decimal("106.20"))

        fixed = Bill("18", discount_type="fixed", discount_value="20")
        fixed.add_product(Product("Item", "100", 1))
        self.assertEqual(fixed.calculate_taxable_amount(), Decimal("80.00"))

    def test_payment_status_and_cancelled_amounts(self):
        bill = Bill()
        bill.add_product(Product("Item", "100", 1))
        self.assertEqual(bill.calculate_pending_amount(), Decimal("118.00"))
        bill.mark_paid("UPI")
        self.assertEqual(bill.calculate_collected_amount(), Decimal("118.00"))
        self.assertEqual(bill.calculate_pending_amount(), Decimal("0.00"))
        bill.cancel()
        self.assertEqual(bill.calculate_collected_amount(), Decimal("0.00"))


if __name__ == "__main__":
    unittest.main()
