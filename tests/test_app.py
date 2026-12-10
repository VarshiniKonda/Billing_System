import unittest

from app import create_app


class AppTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({"TESTING": True})
        self.client = self.app.test_client()

    def generate_bill(self, **overrides):
        data = {
            "customer_name": "Asha",
            "customer_phone": "9876543210",
            "product_name": ["Notebook"],
            "product_price": ["50"],
            "product_quantity": ["1"],
            "tax_rate": "18",
            "discount_type": "none",
            "discount_value": "0",
        }
        data.update(overrides)
        return self.client.post("/generate-bill", data=data)

    def test_dashboard_loads(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Dashboard", response.data)

    def test_create_bill_page_loads(self):
        response = self.client.get("/create-bill")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Create New Bill", response.data)

    def test_valid_bill_generation(self):
        response = self.client.post(
            "/generate-bill",
            data={
                "product_name": ["Notebook", "Pen"],
                "product_price": ["50", "10"],
                "product_quantity": ["3", "2"],
                "tax_rate": "18",
                "customer_name": "Asha",
                "customer_phone": "9876543210",
                "discount_type": "none",
                "discount_value": "0",
            },
            follow_redirects=False,
        )
        self.assertEqual(response.status_code, 302)
        bill = self.app.config["BILLS"][0]
        self.assertEqual(str(bill.calculate_grand_total()), "200.60")
        view = self.client.get(f"/bill/{bill.bill_number}")
        self.assertEqual(view.status_code, 200)
        self.assertIn(b"Notebook", view.data)

    def test_invalid_form_submission(self):
        response = self.client.post(
            "/generate-bill",
            data={
                "product_name": [""],
                "product_price": ["0"],
                "product_quantity": ["0"],
                "tax_rate": "18",
                "customer_name": "Asha",
                "customer_phone": "9876543210",
                "discount_type": "none",
                "discount_value": "0",
            },
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Product name is required", response.data)
        self.assertEqual(self.app.config["BILLS"], [])

    def test_history_and_individual_bill_view(self):
        self.client.post(
            "/generate-bill",
            data={
                "product_name": ["Notebook"],
                "product_price": ["50"],
                "product_quantity": ["1"],
                "tax_rate": "18",
                "customer_name": "Asha",
                "customer_phone": "9876543210",
                "discount_type": "none",
                "discount_value": "0",
            },
        )
        history = self.client.get("/history")
        self.assertEqual(history.status_code, 200)
        self.assertIn(b"BILL-", history.data)
        bill_number = self.app.config["BILLS"][0].bill_number
        self.assertEqual(self.client.get(f"/bill/{bill_number}").status_code, 200)

    def test_invalid_bill_number_returns_404(self):
        self.assertEqual(self.client.get("/bill/INVALID").status_code, 404)

    def test_customer_search_and_management(self):
        self.generate_bill()
        history = self.client.get("/history?q=987654")
        self.assertEqual(history.status_code, 200)
        self.assertIn(b"Asha", history.data)
        customers = self.client.get("/customers?q=Asha")
        self.assertEqual(customers.status_code, 200)
        self.assertIn(b"9876543210", customers.data)

    def test_inventory_stock_and_insufficient_stock(self):
        self.client.post(
            "/products",
            data={
                "name": "Notebook",
                "price": "50",
                "stock": "5",
                "low_stock_threshold": "2",
            },
        )
        self.generate_bill(
            product_id=["1"],
            product_name=["Notebook"],
            product_price=["50"],
            product_quantity=["3"],
        )
        self.assertEqual(self.app.config["INVENTORY"][0].stock, 2)
        response = self.generate_bill(
            product_id=["1"],
            product_name=["Notebook"],
            product_price=["50"],
            product_quantity=["3"],
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(self.app.config["BILLS"]), 1)

    def test_payment_cancel_and_stock_restore(self):
        self.client.post(
            "/products",
            data={
                "name": "Notebook",
                "price": "50",
                "stock": "5",
                "low_stock_threshold": "2",
            },
        )
        self.generate_bill(
            product_id=["1"],
            product_name=["Notebook"],
            product_price=["50"],
            product_quantity=["2"],
        )
        bill_number = self.app.config["BILLS"][0].bill_number
        self.client.post(
            f"/bill/{bill_number}/mark-paid",
            data={"payment_method": "UPI"},
        )
        self.assertEqual(self.app.config["BILLS"][0].payment_status, "Paid")
        self.client.post(
            f"/bill/{bill_number}/mark-paid",
            data={"payment_method": "Cash"},
        )
        self.assertEqual(self.app.config["BILLS"][0].payment_method, "UPI")
        self.client.post(f"/bill/{bill_number}/cancel")
        self.assertTrue(self.app.config["BILLS"][0].cancelled)
        self.assertEqual(self.app.config["INVENTORY"][0].stock, 5)

    def test_reports_and_daily_summary(self):
        self.generate_bill()
        self.assertEqual(self.client.get("/daily-summary").status_code, 200)
        reports = self.client.get("/reports?report_type=daily")
        self.assertEqual(reports.status_code, 200)
        self.assertIn(b"Sales Chart", reports.data)
        export = self.client.get("/reports/export?report_type=daily")
        self.assertEqual(export.status_code, 200)
        self.assertIn(b"text/csv", export.content_type.encode())
        for report_type in ("weekly", "monthly", "range"):
            with self.subTest(report_type=report_type):
                response = self.client.get(f"/reports?report_type={report_type}")
                self.assertEqual(response.status_code, 200)

    def test_edit_unpaid_bill_restores_and_applies_stock(self):
        self.client.post(
            "/products",
            data={
                "name": "Notebook",
                "price": "50",
                "stock": "5",
                "low_stock_threshold": "2",
            },
        )
        self.generate_bill(
            product_id=["1"],
            product_name=["Notebook"],
            product_price=["50"],
            product_quantity=["2"],
        )
        bill_number = self.app.config["BILLS"][0].bill_number
        response = self.client.post(
            f"/bill/{bill_number}/edit",
            data={
                "customer_name": "Asha",
                "customer_phone": "9876543210",
                "product_id": ["1"],
                "product_name": ["Notebook"],
                "product_price": ["50"],
                "product_quantity": ["1"],
                "tax_rate": "18",
                "discount_type": "none",
                "discount_value": "0",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.app.config["INVENTORY"][0].stock, 4)
        self.assertEqual(self.app.config["BILLS"][0].products[0].quantity, 1)

    def test_delete_bill_restores_stock(self):
        self.client.post(
            "/products",
            data={
                "name": "Notebook",
                "price": "50",
                "stock": "5",
                "low_stock_threshold": "2",
            },
        )
        self.generate_bill(
            product_id=["1"],
            product_name=["Notebook"],
            product_price=["50"],
            product_quantity=["2"],
        )
        bill_number = self.app.config["BILLS"][0].bill_number
        response = self.client.post(f"/bill/{bill_number}/delete")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.app.config["BILLS"], [])
        self.assertEqual(self.app.config["INVENTORY"][0].stock, 5)

    def test_paid_bill_cannot_be_edited(self):
        self.generate_bill()
        bill_number = self.app.config["BILLS"][0].bill_number
        self.client.post(
            f"/bill/{bill_number}/mark-paid",
            data={"payment_method": "Cash"},
        )
        response = self.client.get(f"/bill/{bill_number}/edit")
        self.assertEqual(response.status_code, 302)


if __name__ == "__main__":
    unittest.main()
