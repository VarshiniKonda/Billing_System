# Billing System

A complete browser-based billing application built with Python OOP and Flask for a Week 3 mini-project submission.

## Features

- Create bills with customer details and multiple products
- Inventory product management with stock and low-stock alerts
- Percentage and fixed-amount discounts
- Live subtotal, discount, taxable amount, tax, and grand total preview
- Unpaid/Paid status with Cash, UPI, Card, and Other payment methods
- Edit unpaid bills, cancel bills, delete bills, and restore stock
- Customer search and billing history
- Daily summary and daily/weekly/monthly/custom-range reports
- Sales charts, top-selling products, CSV export, and print reports
- Backend validation and accurate Decimal calculations
- Professional printable invoices
- Session billing history and dashboard statistics
- Responsive charcoal and emerald interface
- Unit and Flask application tests

## Technologies

- Python 3
- Flask and Jinja2
- HTML5, CSS3, and JavaScript
- Python `decimal`
- Python `unittest`

## Project Structure

```text
Billing_System/
├── app.py
├── product.py
├── bill.py
├── requirements.txt
├── README.md
├── templates/
├── static/
└── tests/
```

## OOP Concepts

- `Product` encapsulates validated name, price, quantity, and subtotal logic.
- `Bill` stores actual `Product` objects and manages discounts, tax, payment, and lifecycle state.
- `InventoryProduct` encapsulates catalogue price, stock, threshold, and stock operations.
- Object interaction, constructors, methods, validation, structured representations, and readable `repr` output are demonstrated.

## Installation

```powershell
cd D:\Projects\Billing_System
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
```

## Run the Application

```powershell
py app.py
```

Open `http://127.0.0.1:5000` in a browser.

## Run Tests

```powershell
py -m unittest discover -s tests -v
```

## Sample Calculation

For a Notebook at ₹50 with quantity 3 and an 18% tax rate:

- Subtotal: ₹150.00
- Tax: ₹27.00
- Grand Total: ₹177.00

With a 10% discount:

- Subtotal: ₹150.00
- Discount: ₹15.00
- Taxable Amount: ₹135.00
- Tax: ₹24.30
- Grand Total: ₹159.30

## Storage Note

Billing history and inventory are maintained in application memory during the running Flask session. They reset when the server restarts. No database is used.
