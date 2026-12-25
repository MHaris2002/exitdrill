import csv
from pathlib import Path


ROOT = (
    Path(__file__).resolve().parents[1]
    / "datasets"
    / "synthetic"
)


def write_csv(path: Path, records: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=list(records[0].keys()),
        )
        writer.writeheader()
        writer.writerows(records)

    print(f"Created {path.name}: {len(records)} records")


def generate_field_services():
    customers = [
        {
            "customer_id": f"C-{i:03}",
            "customer_name": f"Demo Customer {i}",
            "email": (
                "" if i == 7
                else f"customer{i}@example.invalid"
            ),
        }
        for i in range(1, 21)
    ]

    jobs = [
        {
            "job_id": f"JOB-{i:03}",
            "customer_id": (
                "C-999" if i == 30
                else f"C-{((i - 1) % 20) + 1:03}"
            ),
            "status": (
                "completed" if i <= 15
                else "scheduled"
            ),
            "scheduled_date": (
                "2026-12-20" if i <= 15
                else "2026-12-26"
            ),
        }
        for i in range(1, 31)
    ]

    invoices = [
        {
            "invoice_id": f"INV-{i:03}",
            "job_id": f"JOB-{i:03}",
            "amount": f"{100 + i * 10}.00",
            "currency": "GBP",
        }
        for i in range(1, 15)
    ]

    write_csv(ROOT / "field_services" / "customers.csv", customers)
    write_csv(ROOT / "field_services" / "jobs.csv", jobs)
    write_csv(ROOT / "field_services" / "invoices.csv", invoices)


def generate_retail():
    inventory = [
        {
            "product_id": f"SKU-{i:03}",
            "product_name": f"Demo Product {i}",
            "stock_quantity": 10 + i * 5,
        }
        for i in range(1, 11)
    ]

    orders = [
        {
            "order_id": f"ORD-{i:03}",
            "product_id": (
                "SKU-999" if i == 20
                else f"SKU-{((i - 1) % 10) + 1:03}"
            ),
            "quantity": (i % 3) + 1,
            "status": "pending",
        }
        for i in range(1, 21)
    ]

    payments = [
        {
            "payment_id": f"PAY-{i:03}",
            "order_id": f"ORD-{i:03}",
            "amount": f"{15 + i * 5}.00",
            "currency": "GBP",
        }
        for i in range(1, 20)
    ]

    write_csv(ROOT / "retail" / "inventory.csv", inventory)
    write_csv(ROOT / "retail" / "orders.csv", orders)
    write_csv(ROOT / "retail" / "payments.csv", payments)


if __name__ == "__main__":
    generate_field_services()
    generate_retail()
    print("\nSynthetic dataset generation completed.")
