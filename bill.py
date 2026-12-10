"""Bill model for the billing system."""

from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from uuid import uuid4

from product import Product


class Bill:
    """A bill containing Product objects and configurable tax."""

    def __init__(
        self,
        tax_rate=Decimal("18"),
        bill_number=None,
        created_at=None,
        customer_name="",
        customer_phone="",
        discount_type="none",
        discount_value=Decimal("0"),
        payment_status="Unpaid",
        payment_method="",
        cancelled=False,
    ):
        self.tax_rate = self._validate_tax_rate(tax_rate)
        self.products = []
        self.bill_number = bill_number or f"BILL-{datetime.now().strftime('%Y%m%d')}-{uuid4().hex[:8].upper()}"
        self.created_at = created_at or datetime.now()
        self.customer_name = customer_name.strip() if isinstance(customer_name, str) else ""
        self.customer_phone = customer_phone.strip() if isinstance(customer_phone, str) else ""
        self.discount_type = self._validate_discount_type(discount_type)
        self.discount_value = self._validate_discount_value(discount_value)
        self.payment_status = self._validate_payment_status(payment_status)
        self.payment_method = (
            str(payment_method).strip()
            if self.payment_status == "Paid" and payment_method
            else ""
        )
        self.cancelled = bool(cancelled)
        self.stock_applied = False

    @staticmethod
    def _validate_tax_rate(tax_rate):
        try:
            value = Decimal(str(tax_rate))
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError("Tax rate must be a valid non-negative number.")
        if not value.is_finite() or value < 0:
            raise ValueError("Tax rate cannot be negative.")
        return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    @staticmethod
    def _validate_discount_type(discount_type):
        normalized = str(discount_type).strip().lower()
        if normalized not in ("none", "percentage", "fixed"):
            raise ValueError("Discount type is invalid.")
        return normalized

    @staticmethod
    def _validate_discount_value(discount_value):
        try:
            value = Decimal(str(discount_value))
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError("Discount value must be a valid non-negative number.")
        if not value.is_finite() or value < 0:
            raise ValueError("Discount value cannot be negative.")
        return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    @staticmethod
    def _validate_payment_status(payment_status):
        normalized = str(payment_status).strip().title()
        if normalized not in ("Paid", "Unpaid"):
            raise ValueError("Payment status must be Paid or Unpaid.")
        return normalized

    def add_product(self, product):
        if not isinstance(product, Product):
            raise TypeError("Only Product objects can be added to a bill.")
        self.products.append(product)

    def calculate_subtotal(self):
        total = sum(
            (product.calculate_subtotal() for product in self.products),
            Decimal("0.00"),
        )
        return total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def calculate_tax(self):
        tax = self.calculate_taxable_amount() * self.tax_rate / Decimal("100")
        return tax.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def calculate_grand_total(self):
        total = self.calculate_taxable_amount() + self.calculate_tax()
        return total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def calculate_discount(self):
        subtotal = self.calculate_subtotal()
        if self.discount_type == "percentage":
            if self.discount_value > Decimal("100"):
                raise ValueError("Percentage discount cannot exceed 100%.")
            discount = subtotal * self.discount_value / Decimal("100")
        elif self.discount_type == "fixed":
            if self.discount_value > subtotal:
                raise ValueError("Fixed discount cannot exceed the subtotal.")
            discount = self.discount_value
        else:
            discount = Decimal("0")
        return discount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def calculate_taxable_amount(self):
        taxable = self.calculate_subtotal() - self.calculate_discount()
        return taxable.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def calculate_collected_amount(self):
        if self.cancelled or self.payment_status != "Paid":
            return Decimal("0.00")
        return self.calculate_grand_total()

    def calculate_pending_amount(self):
        if self.cancelled or self.payment_status != "Unpaid":
            return Decimal("0.00")
        return self.calculate_grand_total()

    def calculate_products_sold(self):
        if self.cancelled:
            return 0
        return sum(product.quantity for product in self.products)

    def mark_paid(self, payment_method):
        if self.cancelled:
            raise ValueError("A cancelled bill cannot be marked paid.")
        if self.payment_status == "Paid":
            raise ValueError("This bill is already paid.")
        valid_methods = ("Cash", "UPI", "Card", "Other")
        if payment_method not in valid_methods:
            raise ValueError("Payment method is invalid.")
        self.payment_status = "Paid"
        self.payment_method = payment_method

    def cancel(self):
        if self.cancelled:
            raise ValueError("This bill is already cancelled.")
        self.cancelled = True

    def to_dict(self):
        """Return structured bill details for templates and tests."""
        return {
            "bill_number": self.bill_number,
            "created_at": self.created_at,
            "tax_rate": self.tax_rate,
            "customer_name": self.customer_name,
            "customer_phone": self.customer_phone,
            "discount_type": self.discount_type,
            "discount_value": self.discount_value,
            "discount": self.calculate_discount(),
            "taxable_amount": self.calculate_taxable_amount(),
            "products": [product.to_dict() for product in self.products],
            "subtotal": self.calculate_subtotal(),
            "tax_amount": self.calculate_tax(),
            "grand_total": self.calculate_grand_total(),
            "payment_status": self.payment_status,
            "payment_method": self.payment_method,
            "cancelled": self.cancelled,
        }

    def __repr__(self):
        return (
            f"Bill(bill_number={self.bill_number!r}, "
            f"tax_rate={self.tax_rate}, products={len(self.products)})"
        )
