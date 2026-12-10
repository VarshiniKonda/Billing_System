"""Flask application for the Billing System."""

import csv
import io
import os
import re
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from flask import (
    Flask,
    Response,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from bill import Bill
from product import InventoryProduct, Product


ZERO = Decimal("0.00")
PAYMENT_METHODS = ("Cash", "UPI", "Card", "Other")


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("BILLING_SECRET_KEY", "local-development-only"),
        TESTING=False,
    )
    if test_config:
        app.config.update(test_config)

    app.config["BILLS"] = []
    app.config["INVENTORY"] = []
    app.config["NEXT_PRODUCT_ID"] = 1

    def find_bill(bill_number):
        return next(
            (
                bill
                for bill in app.config["BILLS"]
                if bill.bill_number == bill_number
            ),
            None,
        )

    def find_inventory(product_id):
        return next(
            (
                item
                for item in app.config["INVENTORY"]
                if item.product_id == str(product_id)
            ),
            None,
        )

    def parse_decimal(value, label, minimum=ZERO, allow_zero=True):
        try:
            parsed = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError(f"{label} must be a valid number.")
        if not parsed.is_finite():
            raise ValueError(f"{label} must be a valid number.")
        if parsed < minimum:
            raise ValueError(f"{label} cannot be negative.")
        if not allow_zero and parsed == 0:
            raise ValueError(f"{label} must be greater than zero.")
        return parsed.quantize(Decimal("0.01"))

    def parse_integer(value, label, minimum=1):
        if isinstance(value, bool):
            raise ValueError(f"{label} must be a positive integer.")
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            raise ValueError(f"{label} must be a positive integer.")
        if parsed < minimum or str(value).strip() not in (str(parsed), f"{parsed}.0"):
            raise ValueError(f"{label} must be a positive integer.")
        return parsed

    def validate_customer(name, phone):
        name = str(name or "").strip()
        phone = str(phone or "").strip()
        if not name:
            raise ValueError("Customer name is required.")
        if not phone:
            raise ValueError("Customer phone number is required.")
        if not re.fullmatch(r"[0-9+() -]{7,20}", phone):
            raise ValueError("Customer phone number is invalid.")
        if sum(character.isdigit() for character in phone) < 7:
            raise ValueError("Customer phone number is invalid.")
        return name, phone

    def parse_date(value, fallback=None):
        try:
            return date.fromisoformat(value)
        except (TypeError, ValueError):
            if fallback is not None:
                return fallback
            raise ValueError("A valid date is required.")

    def active_bills():
        return [bill for bill in app.config["BILLS"] if not bill.cancelled]

    def restore_bill_stock(bill):
        if not bill.stock_applied:
            return
        for product in bill.products:
            if product.product_id:
                inventory = find_inventory(product.product_id)
                if inventory:
                    inventory.add_stock(product.quantity)
        bill.stock_applied = False

    def apply_bill_stock(bill):
        for product in bill.products:
            if product.product_id:
                inventory = find_inventory(product.product_id)
                if inventory is None:
                    raise ValueError(
                        f"Inventory product not found for {product.name}."
                    )
                inventory.reduce_stock(product.quantity)
        bill.stock_applied = True

    def build_products_from_form():
        names = request.form.getlist("product_name")
        prices = request.form.getlist("product_price")
        quantities = request.form.getlist("product_quantity")
        ids = request.form.getlist("product_id")
        if not names or len(names) != len(prices) or len(names) != len(quantities):
            raise ValueError("Add at least one valid product.")
        if ids and len(ids) != len(names):
            raise ValueError("Product selections are invalid.")
        if not ids:
            ids = [""] * len(names)

        products = []
        errors = []
        for index, (name, price, quantity, product_id) in enumerate(
            zip(names, prices, quantities, ids), start=1
        ):
            try:
                inventory = find_inventory(product_id) if product_id else None
                if inventory:
                    products.append(
                        Product(
                            inventory.name,
                            inventory.price,
                            quantity,
                            product_id=inventory.product_id,
                        )
                    )
                else:
                    products.append(Product(name, price, quantity))
            except ValueError as exc:
                errors.append(f"Product {index}: {exc}")
        if errors:
            raise ValueError(" ".join(errors))
        return products

    def validate_inventory_quantities(products, old_bill=None):
        desired = {}
        for product in products:
            if product.product_id:
                desired[product.product_id] = (
                    desired.get(product.product_id, 0) + product.quantity
                )
        restored = {}
        if old_bill:
            for product in old_bill.products:
                if product.product_id:
                    restored[product.product_id] = (
                        restored.get(product.product_id, 0) + product.quantity
                    )
        for product_id, quantity in desired.items():
            inventory = find_inventory(product_id)
            if inventory is None:
                raise ValueError("Selected inventory product no longer exists.")
            available = inventory.stock + restored.get(product_id, 0)
            if quantity > available:
                raise ValueError(
                    f"Insufficient stock for {inventory.name}. "
                    f"Available: {available}."
                )

    def build_bill_from_form(bill_number=None, created_at=None):
        customer_name, customer_phone = validate_customer(
            request.form.get("customer_name"),
            request.form.get("customer_phone"),
        )
        tax_rate = parse_decimal(request.form.get("tax_rate", "18"), "Tax rate")
        discount_type = request.form.get("discount_type", "none")
        discount_value = parse_decimal(
            request.form.get("discount_value", "0"), "Discount value"
        )
        products = build_products_from_form()
        bill = Bill(
            tax_rate=tax_rate,
            bill_number=bill_number,
            created_at=created_at,
            customer_name=customer_name,
            customer_phone=customer_phone,
            discount_type=discount_type,
            discount_value=discount_value,
        )
        for product in products:
            bill.add_product(product)
        bill.calculate_discount()
        return bill

    def dashboard_summary():
        bills = app.config["BILLS"]
        active = active_bills()
        total_sales = sum(
            (bill.calculate_grand_total() for bill in active), ZERO
        )
        paid = sum(
            (bill.calculate_collected_amount() for bill in active), ZERO
        )
        pending = sum(
            (bill.calculate_pending_amount() for bill in active), ZERO
        )
        completed = [bill for bill in active if bill.payment_status == "Paid"]
        latest = active[-1] if active else None
        return {
            "total_bills": len(bills),
            "total_sales": total_sales.quantize(Decimal("0.01")),
            "total_products": sum(bill.calculate_products_sold() for bill in active),
            "latest_amount": (
                latest.calculate_grand_total() if latest else ZERO
            ),
            "paid_amount": paid.quantize(Decimal("0.01")),
            "pending_amount": pending.quantize(Decimal("0.01")),
            "paid_bills": len(completed),
            "unpaid_bills": len(active) - len(completed),
            "cancelled_bills": len(bills) - len(active),
        }

    def summary_for_bills(bills):
        active = [bill for bill in bills if not bill.cancelled]
        paid = [bill for bill in active if bill.payment_status == "Paid"]
        unpaid = [bill for bill in active if bill.payment_status == "Unpaid"]
        return {
            "total_bills": len(bills),
            "paid_bills": len(paid),
            "unpaid_bills": len(unpaid),
            "cancelled_bills": len(bills) - len(active),
            "total_sales": sum(
                (bill.calculate_grand_total() for bill in active), ZERO
            ).quantize(Decimal("0.01")),
            "collected": sum(
                (bill.calculate_collected_amount() for bill in active), ZERO
            ).quantize(Decimal("0.01")),
            "pending": sum(
                (bill.calculate_pending_amount() for bill in active), ZERO
            ).quantize(Decimal("0.01")),
            "discounts": sum(
                (bill.calculate_discount() for bill in active), ZERO
            ).quantize(Decimal("0.01")),
            "tax": sum(
                (bill.calculate_tax() for bill in active), ZERO
            ).quantize(Decimal("0.01")),
            "products_sold": sum(
                bill.calculate_products_sold() for bill in active
            ),
        }

    def report_data(report_type, selected_date=None, selected_week=None,
                    selected_month=None, start_date=None, end_date=None):
        today = date.today()
        if report_type == "daily":
            target = parse_date(selected_date, today)
            start, end = target, target
        elif report_type == "weekly":
            target = parse_date(selected_week, today)
            start = target - timedelta(days=target.weekday())
            end = start + timedelta(days=6)
        elif report_type == "monthly":
            if selected_month:
                year, month = (int(part) for part in selected_month.split("-"))
            else:
                year, month = today.year, today.month
            start = date(year, month, 1)
            if month == 12:
                end = date(year + 1, 1, 1) - timedelta(days=1)
            else:
                end = date(year, month + 1, 1) - timedelta(days=1)
        else:
            start = parse_date(start_date)
            end = parse_date(end_date)
            if start > end:
                raise ValueError("Start date cannot be after end date.")

        bills = [
            bill
            for bill in app.config["BILLS"]
            if start <= bill.created_at.date() <= end
        ]
        summary = summary_for_bills(bills)

        breakdown = []
        cursor = start
        while cursor <= end:
            day_bills = [
                bill for bill in bills if bill.created_at.date() == cursor
            ]
            day_summary = summary_for_bills(day_bills)
            breakdown.append(
                {
                    "label": cursor.strftime("%d %b"),
                    "date": cursor,
                    "bill_count": day_summary["total_bills"],
                    "sales": day_summary["total_sales"],
                    "collected": day_summary["collected"],
                    "pending": day_summary["pending"],
                }
            )
            cursor += timedelta(days=1)

        product_totals = {}
        for bill in bills:
            if bill.cancelled:
                continue
            for product in bill.products:
                key = product.product_id or product.name
                existing = product_totals.setdefault(
                    key,
                    {"name": product.name, "quantity": 0, "sales": ZERO},
                )
                existing["quantity"] += product.quantity
                existing["sales"] += product.calculate_subtotal()
        top_products = sorted(
            product_totals.values(),
            key=lambda item: (item["sales"], item["quantity"]),
            reverse=True,
        )[:10]

        return {
            "report_type": report_type,
            "start": start,
            "end": end,
            "bills": bills,
            "summary": summary,
            "breakdown": breakdown,
            "top_products": top_products,
        }

    @app.route("/")
    def dashboard():
        summary = dashboard_summary()
        low_stock = [
            item for item in app.config["INVENTORY"] if item.is_low_stock()
        ]
        today = date.today()
        today_bills = [
            bill
            for bill in app.config["BILLS"]
            if bill.created_at.date() == today
        ]
        daily = summary_for_bills(today_bills)
        return render_template(
            "dashboard.html",
            summary=summary,
            recent_bills=list(reversed(app.config["BILLS"]))[:5],
            low_stock=low_stock,
            daily=daily,
            active_page="dashboard",
        )

    @app.route("/create-bill")
    def create_bill():
        return render_template(
            "create_bill.html",
            active_page="create",
            tax_rate=Decimal("18"),
            inventory=app.config["INVENTORY"],
        )

    @app.route("/generate-bill", methods=["POST"])
    def generate_bill():
        try:
            bill = build_bill_from_form()
            validate_inventory_quantities(bill.products)
            apply_bill_stock(bill)
        except (ValueError, TypeError) as exc:
            flash(str(exc), "error")
            return redirect(url_for("create_bill"))
        app.config["BILLS"].append(bill)
        flash("Bill generated successfully.", "success")
        return redirect(url_for("view_bill", bill_number=bill.bill_number))

    @app.route("/history")
    def history():
        query = request.args.get("q", "").strip().lower()
        bills = app.config["BILLS"]
        if query:
            bills = [
                bill
                for bill in bills
                if query in bill.customer_name.lower()
                or query in bill.customer_phone.lower()
                or query in bill.bill_number.lower()
            ]
        return render_template(
            "history.html",
            bills=list(reversed(bills)),
            query=query,
            active_page="history",
        )

    @app.route("/customers")
    def customers():
        query = request.args.get("q", "").strip().lower()
        customer_map = {}
        for bill in app.config["BILLS"]:
            key = (bill.customer_name.lower(), bill.customer_phone)
            item = customer_map.setdefault(
                key,
                {
                    "name": bill.customer_name,
                    "phone": bill.customer_phone,
                    "bills": [],
                },
            )
            item["bills"].append(bill)
        customers_list = list(customer_map.values())
        if query:
            customers_list = [
                item
                for item in customers_list
                if query in item["name"].lower() or query in item["phone"].lower()
            ]
        return render_template(
            "customers.html",
            customers=customers_list,
            query=query,
            active_page="customers",
        )

    @app.route("/bill/<bill_number>")
    def view_bill(bill_number):
        bill = find_bill(bill_number)
        if bill is None:
            return render_template("404.html", active_page=None), 404
        return render_template("invoice.html", bill=bill, active_page=None)

    @app.route("/bill/<bill_number>/edit")
    def edit_bill(bill_number):
        bill = find_bill(bill_number)
        if bill is None:
            return render_template("404.html", active_page=None), 404
        if bill.payment_status == "Paid":
            flash("Paid bills cannot be edited.", "error")
            return redirect(url_for("view_bill", bill_number=bill_number))
        if bill.cancelled:
            flash("Cancelled bills cannot be edited.", "error")
            return redirect(url_for("view_bill", bill_number=bill_number))
        return render_template(
            "edit_bill.html",
            bill=bill,
            inventory=app.config["INVENTORY"],
            active_page="history",
        )

    @app.route("/bill/<bill_number>/edit", methods=["POST"])
    def update_bill(bill_number):
        bill = find_bill(bill_number)
        if bill is None:
            return render_template("404.html", active_page=None), 404
        if bill.payment_status == "Paid" or bill.cancelled:
            flash("Only unpaid, active bills can be edited.", "error")
            return redirect(url_for("view_bill", bill_number=bill_number))
        try:
            updated = build_bill_from_form(
                bill_number=bill.bill_number, created_at=bill.created_at
            )
            validate_inventory_quantities(updated.products, old_bill=bill)
            restore_bill_stock(bill)
            apply_bill_stock(updated)
            bill.customer_name = updated.customer_name
            bill.customer_phone = updated.customer_phone
            bill.tax_rate = updated.tax_rate
            bill.discount_type = updated.discount_type
            bill.discount_value = updated.discount_value
            bill.products = updated.products
            bill.stock_applied = True
        except (ValueError, TypeError) as exc:
            flash(str(exc), "error")
            return redirect(url_for("edit_bill", bill_number=bill_number))
        flash("Bill updated successfully.", "success")
        return redirect(url_for("view_bill", bill_number=bill_number))

    @app.route("/bill/<bill_number>/mark-paid", methods=["POST"])
    def mark_paid(bill_number):
        bill = find_bill(bill_number)
        if bill is None:
            return render_template("404.html", active_page=None), 404
        method = request.form.get("payment_method", "")
        try:
            bill.mark_paid(method)
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("view_bill", bill_number=bill_number))
        flash(f"Bill marked paid by {method}.", "success")
        return redirect(url_for("view_bill", bill_number=bill_number))

    @app.route("/bill/<bill_number>/cancel", methods=["POST"])
    def cancel_bill(bill_number):
        bill = find_bill(bill_number)
        if bill is None:
            return render_template("404.html", active_page=None), 404
        try:
            restore_bill_stock(bill)
            bill.cancel()
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("view_bill", bill_number=bill_number))
        flash("Bill cancelled and stock restored.", "success")
        return redirect(url_for("view_bill", bill_number=bill_number))

    @app.route("/bill/<bill_number>/delete", methods=["POST"])
    def delete_bill(bill_number):
        bill = find_bill(bill_number)
        if bill is None:
            return render_template("404.html", active_page=None), 404
        restore_bill_stock(bill)
        app.config["BILLS"].remove(bill)
        flash("Bill deleted and stock restored.", "success")
        return redirect(url_for("history"))

    @app.route("/products")
    def products():
        query = request.args.get("q", "").strip().lower()
        inventory = app.config["INVENTORY"]
        if query:
            inventory = [
                item for item in inventory if query in item.name.lower()
            ]
        return render_template(
            "products.html",
            inventory=inventory,
            query=query,
            active_page="products",
        )

    @app.route("/products", methods=["POST"])
    def add_product():
        try:
            product = InventoryProduct(
                app.config["NEXT_PRODUCT_ID"],
                request.form.get("name"),
                request.form.get("price"),
                request.form.get("stock"),
                request.form.get("low_stock_threshold", "5"),
            )
            app.config["NEXT_PRODUCT_ID"] += 1
            app.config["INVENTORY"].append(product)
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("products"))
        flash("Product added successfully.", "success")
        return redirect(url_for("products"))

    @app.route("/products/<product_id>/edit", methods=["POST"])
    def edit_product(product_id):
        product = find_inventory(product_id)
        if product is None:
            return render_template("404.html", active_page=None), 404
        try:
            product.update(
                request.form.get("name"),
                request.form.get("price"),
                request.form.get("stock"),
                request.form.get("low_stock_threshold"),
            )
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("products"))
        flash("Product updated successfully.", "success")
        return redirect(url_for("products"))

    @app.route("/products/<product_id>/delete", methods=["POST"])
    def delete_product(product_id):
        product = find_inventory(product_id)
        if product is None:
            return render_template("404.html", active_page=None), 404
        referenced = any(
            p.product_id == product_id
            for bill in app.config["BILLS"]
            for p in bill.products
        )
        if referenced:
            flash("Product cannot be deleted because billing history references it.", "error")
            return redirect(url_for("products"))
        app.config["INVENTORY"].remove(product)
        flash("Product deleted successfully.", "success")
        return redirect(url_for("products"))

    @app.route("/daily-summary")
    def daily_summary():
        selected = parse_date(request.args.get("date"), date.today())
        bills = [
            bill
            for bill in app.config["BILLS"]
            if bill.created_at.date() == selected
        ]
        return render_template(
            "daily_summary.html",
            selected_date=selected,
            summary=summary_for_bills(bills),
            bills=list(reversed(bills)),
            active_page="summary",
        )

    @app.route("/reports")
    def reports():
        report_type = request.args.get("report_type", "daily")
        if report_type not in ("daily", "weekly", "monthly", "range"):
            report_type = "daily"
        try:
            data = report_data(
                report_type,
                selected_date=request.args.get("date"),
                selected_week=request.args.get("week"),
                selected_month=request.args.get("month"),
                start_date=request.args.get("start_date"),
                end_date=request.args.get("end_date"),
            )
        except (ValueError, TypeError) as exc:
            flash(str(exc), "error")
            data = report_data("daily")
        return render_template(
            "reports.html",
            data=data,
            report_type=report_type,
            active_page="reports",
        )

    @app.route("/reports/export")
    def export_report():
        report_type = request.args.get("report_type", "daily")
        try:
            data = report_data(
                report_type,
                selected_date=request.args.get("date"),
                selected_week=request.args.get("week"),
                selected_month=request.args.get("month"),
                start_date=request.args.get("start_date"),
                end_date=request.args.get("end_date"),
            )
        except (ValueError, TypeError) as exc:
            flash(str(exc), "error")
            return redirect(url_for("reports"))

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(
            [
                "Bill Number",
                "Date",
                "Customer",
                "Phone",
                "Status",
                "Subtotal",
                "Discount",
                "Tax",
                "Grand Total",
                "Payment Method",
            ]
        )
        for bill in data["bills"]:
            writer.writerow(
                [
                    bill.bill_number,
                    bill.created_at.strftime("%Y-%m-%d %H:%M"),
                    bill.customer_name,
                    bill.customer_phone,
                    "Cancelled" if bill.cancelled else bill.payment_status,
                    f"{bill.calculate_subtotal():.2f}",
                    f"{bill.calculate_discount():.2f}",
                    f"{bill.calculate_tax():.2f}",
                    f"{bill.calculate_grand_total():.2f}",
                    bill.payment_method,
                ]
            )
        response = Response(output.getvalue(), mimetype="text/csv")
        response.headers["Content-Disposition"] = (
            f"attachment; filename={report_type}-sales-report.csv"
        )
        return response

    @app.route("/about")
    def about():
        return render_template("about.html", active_page="about")

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("404.html", active_page=None), 404

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)
