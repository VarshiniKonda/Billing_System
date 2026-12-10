(function () {
    const menuButton = document.getElementById("menu-button");
    const sidebar = document.getElementById("sidebar");
    if (menuButton && sidebar) {
        menuButton.addEventListener("click", () => sidebar.classList.toggle("open"));
    }

    const dateBadge = document.getElementById("current-date");
    if (dateBadge) {
        dateBadge.textContent = new Intl.DateTimeFormat("en-IN", {
            day: "numeric", month: "short", year: "numeric"
        }).format(new Date());
    }

    document.querySelectorAll(".confirm-form").forEach((form) => {
        form.addEventListener("submit", (event) => {
            if (!window.confirm(form.dataset.confirm || "Are you sure?")) {
                event.preventDefault();
            }
        });
    });

    const reportType = document.getElementById("report-type");
    if (reportType) {
        const toggleReportFields = () => {
            document.querySelectorAll(".report-field").forEach((field) => {
                field.style.display = "none";
            });
            document.querySelectorAll("." + reportType.value + "-field").forEach((field) => {
                field.style.display = "grid";
            });
        };
        reportType.addEventListener("change", toggleReportFields);
        toggleReportFields();
    }

    const form = document.getElementById("bill-form");
    if (!form) return;

    const list = document.getElementById("product-list");
    const addButton = document.getElementById("add-product");
    const taxRate = document.getElementById("tax-rate");
    const discountType = document.getElementById("discount-type");
    const discountValue = document.getElementById("discount-value");
    const subtotalOutput = document.getElementById("preview-subtotal");
    const discountOutput = document.getElementById("preview-discount");
    const taxableOutput = document.getElementById("preview-taxable");
    const taxOutput = document.getElementById("preview-tax");
    const grandOutput = document.getElementById("preview-grand");
    const taxRateOutput = document.getElementById("preview-tax-rate");

    function money(value) {
        return "₹" + value.toLocaleString("en-IN", {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        });
    }

    function updatePreview() {
        let subtotal = 0;
        list.querySelectorAll(".product-row").forEach((row) => {
            const price = Number(row.querySelector('[name="product_price"]').value);
            const quantity = Number(row.querySelector('[name="product_quantity"]').value);
            if (price > 0 && quantity > 0) subtotal += price * quantity;
        });
        const rate = Math.max(0, Number(taxRate.value) || 0);
        const discountInput = Math.max(0, Number(discountValue.value) || 0);
        let discount = 0;
        if (discountType.value === "percentage") {
            discount = subtotal * Math.min(discountInput, 100) / 100;
        } else if (discountType.value === "fixed") {
            discount = Math.min(discountInput, subtotal);
        }
        const taxable = Math.max(0, subtotal - discount);
        const tax = taxable * rate / 100;
        subtotalOutput.textContent = money(subtotal);
        discountOutput.textContent = money(discount);
        taxableOutput.textContent = money(taxable);
        taxOutput.textContent = money(tax);
        grandOutput.textContent = money(taxable + tax);
        taxRateOutput.textContent = rate.toFixed(2).replace(/\.?0+$/, "");
    }

    function updateRemoveButtons() {
        const rows = list.querySelectorAll(".product-row");
        rows.forEach((row) => {
            row.querySelector(".remove-button").disabled = rows.length === 1;
        });
    }

    function applyInventorySelection(select) {
        const row = select.closest(".product-row");
        const option = select.options[select.selectedIndex];
        const nameInput = row.querySelector('[name="product_name"]');
        const priceInput = row.querySelector('[name="product_price"]');
        if (select.value) {
            nameInput.value = option.dataset.name || "";
            priceInput.value = option.dataset.price || "";
            nameInput.readOnly = true;
            priceInput.readOnly = true;
        } else {
            nameInput.readOnly = false;
            priceInput.readOnly = false;
        }
        updatePreview();
    }

    addButton.addEventListener("click", () => {
        const row = list.firstElementChild.cloneNode(true);
        row.querySelectorAll("input").forEach((input) => {
            input.value = "";
            input.readOnly = false;
        });
        row.querySelector("select").selectedIndex = 0;
        list.appendChild(row);
        updateRemoveButtons();
        updatePreview();
    });

    list.addEventListener("click", (event) => {
        if (!event.target.classList.contains("remove-button")) return;
        event.target.closest(".product-row").remove();
        updateRemoveButtons();
        updatePreview();
    });

    list.addEventListener("change", (event) => {
        if (event.target.classList.contains("inventory-select")) {
            applyInventorySelection(event.target);
        }
    });

    list.querySelectorAll(".inventory-select").forEach((select) => {
        if (select.value) applyInventorySelection(select);
    });
    form.addEventListener("input", updatePreview);
    updateRemoveButtons();
    updatePreview();
})();
