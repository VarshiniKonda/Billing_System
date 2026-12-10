"""Product model for the billing system."""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


class Product:
    """A billable product with validated name, price, and quantity."""

    def __init__(self, name, price, quantity, product_id=None):
        self.name = self._validate_name(name)
        self.price = self._validate_price(price)
        self.quantity = self._validate_quantity(quantity)
        self.product_id = product_id

    @staticmethod
    def _validate_name(name):
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Product name is required.")
        return name.strip()

    @staticmethod
    def _validate_price(price):
        try:
            value = Decimal(str(price))
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError("Price must be a valid positive number.")
        if not value.is_finite() or value <= 0:
            raise ValueError("Price must be greater than zero.")
        return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    @staticmethod
    def _validate_quantity(quantity):
        if isinstance(quantity, bool):
            raise ValueError("Quantity must be a positive integer.")
        try:
            value = int(quantity)
        except (TypeError, ValueError):
            raise ValueError("Quantity must be a positive integer.")
        if value <= 0 or str(quantity).strip() not in (str(value), f"{value}.0"):
            raise ValueError("Quantity must be a positive integer.")
        return value

    def calculate_subtotal(self):
        """Return price multiplied by quantity, rounded to two decimals."""
        return (self.price * self.quantity).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    def to_dict(self):
        """Return a structured representation for templates and tests."""
        return {
            "name": self.name,
            "price": self.price,
            "quantity": self.quantity,
            "subtotal": self.calculate_subtotal(),
            "product_id": self.product_id,
        }

    def __repr__(self):
        return (
            f"Product(name={self.name!r}, price={self.price}, "
            f"quantity={self.quantity})"
        )


class InventoryProduct:
    """A managed catalogue product with stock and low-stock settings."""

    def __init__(
        self,
        product_id,
        name,
        price,
        stock,
        low_stock_threshold=5,
    ):
        self.product_id = str(product_id)
        self.name = Product._validate_name(name)
        self.price = Product._validate_price(price)
        self.stock = self._validate_non_negative_integer(stock, "Stock")
        self.low_stock_threshold = self._validate_non_negative_integer(
            low_stock_threshold, "Low-stock threshold"
        )

    @staticmethod
    def _validate_non_negative_integer(value, label):
        if isinstance(value, bool):
            raise ValueError(f"{label} must be a non-negative integer.")
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            raise ValueError(f"{label} must be a non-negative integer.")
        if parsed < 0 or str(value).strip() not in (str(parsed), f"{parsed}.0"):
            raise ValueError(f"{label} must be a non-negative integer.")
        return parsed

    def is_low_stock(self):
        return self.stock <= self.low_stock_threshold

    def add_stock(self, quantity):
        quantity = Product._validate_quantity(quantity)
        self.stock += quantity

    def reduce_stock(self, quantity):
        quantity = Product._validate_quantity(quantity)
        if quantity > self.stock:
            raise ValueError(
                f"Insufficient stock for {self.name}. Available: {self.stock}."
            )
        self.stock -= quantity

    def update(self, name, price, stock, low_stock_threshold):
        self.name = Product._validate_name(name)
        self.price = Product._validate_price(price)
        self.stock = self._validate_non_negative_integer(stock, "Stock")
        self.low_stock_threshold = self._validate_non_negative_integer(
            low_stock_threshold, "Low-stock threshold"
        )

    def to_dict(self):
        return {
            "product_id": self.product_id,
            "name": self.name,
            "price": self.price,
            "stock": self.stock,
            "low_stock_threshold": self.low_stock_threshold,
            "low_stock": self.is_low_stock(),
        }
