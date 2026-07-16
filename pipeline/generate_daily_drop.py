"""
Simulates an upstream ERP dropping a daily extract into the dropzone folder.
Same filename every run (daily_sales_extract.csv) -- this mimics a real source
system that always writes to the same path, which is why the pipeline downstream
has to be built around overwrite-triggered events + idempotent merge, not
filename-based dedup.

Usage:
    python3 generate_daily_drop.py            # one drop, random rows
    python3 generate_daily_drop.py --loop 5 30 # 5 drops, 30s apart (for demoing the watcher)
"""
import csv
import random
import sys
import time
from datetime import datetime
from pathlib import Path

DROPZONE = Path(__file__).resolve().parent.parent / "dropzone"
DROPZONE.mkdir(exist_ok=True)
FILE_NAME = "daily_sales_extract.csv"

ACCOUNT_IDS = [f"ACC{i:04d}" for i in range(1, 31)]
PRODUCT_IDS = [f"PRD{i:04d}" for i in range(1, 21)]
REPS = ["Alex Morgan", "Emma Schulz", "Omar Khalid", "Priya Nair"]


def build_batch(n_rows=None):
    n_rows = n_rows or random.randint(15, 60)
    rows = []
    for i in range(n_rows):
        qty = random.randint(1, 100)
        price = round(random.uniform(30, 4000), 2)
        rows.append({
            "order_id": f"SO-DROP-{int(time.time())}-{i:03d}",
            "account_id": random.choice(ACCOUNT_IDS),
            "product_id": random.choice(PRODUCT_IDS),
            "sales_rep": random.choice(REPS),
            "order_date": datetime.now().date().isoformat(),
            "quantity": qty,
            "unit_price_usd": price,
            "total_amount_usd": round(qty * price, 2),
            "order_status": random.choice(["Processing", "Completed", "Shipped"]),
            "channel": random.choice(["Direct", "Distributor", "Online Portal"]),
            "extract_batch_ts": datetime.utcnow().isoformat(),
        })
    return rows


def drop_file():
    rows = build_batch()
    path = DROPZONE / FILE_NAME
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    print(f"[{datetime.now().isoformat()}] dropped {len(rows)} rows -> {path}")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--loop":
        count, interval = int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 30
        for _ in range(count):
            drop_file()
            time.sleep(interval)
    else:
        drop_file()
