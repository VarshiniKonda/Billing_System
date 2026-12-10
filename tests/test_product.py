import unittest

from product import InventoryProduct, Product


class ProductTests(unittest.TestCase):
    def test_valid_product_creation(self):
        product = Product("Notebook", "50", 3)
        self.assertEqual(product.name, "Notebook")
        self.assertEqual(str(product.price), "50.00")
        self.assertEqual(product.quantity, 3)

    def test_subtotal_calculation(self):
        self.assertEqual(str(Product("Notebook", "50", 3).calculate_subtotal()), "150.00")

    def test_empty_name(self):
        with self.assertRaises(ValueError):
            Product("   ", 50, 1)

    def test_invalid_price(self):
        for price in (0, -1, "abc"):
            with self.subTest(price=price), self.assertRaises(ValueError):
                Product("Item", price, 1)

    def test_invalid_quantity(self):
        for quantity in (0, -1, 1.5, "abc"):
            with self.subTest(quantity=quantity), self.assertRaises(ValueError):
                Product("Item", 10, quantity)

    def test_inventory_validation_and_low_stock(self):
        item = InventoryProduct("1", "Notebook", "50", "2", "5")
        self.assertTrue(item.is_low_stock())
        item.reduce_stock(2)
        self.assertEqual(item.stock, 0)
        with self.assertRaises(ValueError):
            item.reduce_stock(1)


if __name__ == "__main__":
    unittest.main()
