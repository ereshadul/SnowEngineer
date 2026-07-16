"""
SnowEngineer / GlobalTrader Inc - base data generator
Creates the core CSVs that get bulk-loaded once at Phase 0 (T005-style bootstrap).
"""
import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"

random.seed(42)

REPS = ["Alex Morgan", "Emma Schulz", "Omar Khalid", "Priya Nair"]
INDUSTRIES = ["Manufacturing", "Aerospace", "Logistics", "Retail", "Energy",
              "Healthcare", "Construction", "Technology", "Automotive", "Agriculture"]
REGIONS = ["North America", "EMEA", "APAC", "LATAM"]
CITIES = [("Chicago", "USA"), ("Denver", "USA"), ("Toronto", "Canada"),
          ("Berlin", "Germany"), ("Manchester", "UK"), ("Singapore", "Singapore"),
          ("Sydney", "Australia"), ("Sao Paulo", "Brazil"), ("Dallas", "USA"),
          ("Amsterdam", "Netherlands")]

ANCHOR_ACCOUNTS = ["Meridian Industrial Group", "Vantix Aerospace Systems"]
OTHER_ACCOUNT_NAMES = [
    "Northgate Freight Co", "Cascadia Robotics", "Ironhaven Steelworks",
    "Bluepeak Logistics", "Solenna Energy", "Redwood Farms Cooperative",
    "Talos Defense Systems", "Marlowe Retail Group", "Crestline Construction",
    "Ambervale Pharmaceuticals", "Orbital Components Inc", "Kestrel Automotive",
    "Driftwood Textiles", "Summit Ridge Mining", "Pelican Bay Shipping",
    "Granite Peak Utilities", "Larkspur Medical Devices", "Fenwick Data Systems",
    "Coppervale Manufacturing", "Ashgrove Electronics", "Thornfield Agritech",
    "Basalt Petrochemicals", "Windmere Insurance Group", "Palisade Foods",
    "Nova Circuit Technologies", "Anchorline Marine", "Highfield Aviation",
    "Sablewood Timber Co", "Quartzite Materials", "Brightline Telecom",
]

PRODUCT_CATALOG = [
    ("Precision Bearing Set", "Industrial Components", 240.00),
    ("Hydraulic Actuator", "Industrial Components", 1850.00),
    ("Titanium Fastener Kit", "Aerospace Parts", 620.00),
    ("Avionics Sensor Module", "Aerospace Parts", 4200.00),
    ("Freight Pallet Tracker", "Logistics Tech", 89.00),
    ("Cold Chain Monitor", "Logistics Tech", 145.00),
    ("Solar Inverter 5kW", "Energy Systems", 980.00),
    ("Grid Battery Module", "Energy Systems", 3100.00),
    ("Industrial PLC Controller", "Automation", 1275.00),
    ("Robotic Arm Gripper", "Automation", 2650.00),
    ("Steel Coil 4mm", "Raw Materials", 410.00),
    ("Aluminum Sheet 2mm", "Raw Materials", 260.00),
    ("Medical Grade Tubing", "Healthcare Supplies", 34.00),
    ("Diagnostic Sensor Kit", "Healthcare Supplies", 560.00),
    ("Warehouse RFID Scanner", "Logistics Tech", 310.00),
    ("CNC Cutting Tool Set", "Industrial Components", 890.00),
    ("Turbine Blade Coating", "Aerospace Parts", 5400.00),
    ("Fleet Telematics Unit", "Logistics Tech", 215.00),
    ("Power Distribution Unit", "Energy Systems", 1490.00),
    ("Conveyor Belt Motor", "Automation", 730.00),
]


def gen_accounts(n=30):
    rows = []
    names = ANCHOR_ACCOUNTS + random.sample(OTHER_ACCOUNT_NAMES, n - len(ANCHOR_ACCOUNTS))
    for i, name in enumerate(names, start=1):
        city, country = random.choice(CITIES)
        rows.append({
            "account_id": f"ACC{i:04d}",
            "account_name": name,
            "industry": random.choice(INDUSTRIES),
            "region": random.choice(REGIONS),
            "city": city,
            "country": country,
            "annual_revenue_usd": random.randint(2, 480) * 1_000_000,
            "employee_count": random.randint(50, 12000),
            "account_owner": random.choice(REPS),
            "created_date": (datetime(2023, 1, 1) + timedelta(days=random.randint(0, 900))).date().isoformat(),
            "is_active": random.choice(["TRUE", "TRUE", "TRUE", "FALSE"]),
        })
    return rows


def gen_contacts(accounts, per_account=(1, 3)):
    first = ["James", "Maria", "Wei", "Fatima", "Liam", "Sofia", "Noah", "Aisha",
              "Lucas", "Elena", "Kenji", "Grace", "Diego", "Nadia", "Ivan", "Priya"]
    last = ["Whitfield", "Nakamura", "Alvarez", "Petrov", "Okafor", "Lindqvist",
             "Bianchi", "Kowalski", "Mercer", "Haddad", "Fontaine", "Reyes"]
    rows = []
    cid = 1
    for acc in accounts:
        for _ in range(random.randint(*per_account)):
            fn, ln = random.choice(first), random.choice(last)
            rows.append({
                "contact_id": f"CON{cid:05d}",
                "account_id": acc["account_id"],
                "first_name": fn,
                "last_name": ln,
                "title": random.choice(["Procurement Manager", "VP Operations", "Plant Director",
                                          "Supply Chain Lead", "CFO", "IT Director", "Buyer"]),
                "email": f"{fn.lower()}.{ln.lower()}@{acc['account_name'].split()[0].lower()}.com",
                "phone": f"+1-{random.randint(200,999)}-{random.randint(200,999)}-{random.randint(1000,9999)}",
                "is_primary": "TRUE" if _ == 0 else "FALSE",
            })
            cid += 1
    return rows


def gen_products():
    rows = []
    for i, (name, category, price) in enumerate(PRODUCT_CATALOG, start=1):
        rows.append({
            "product_id": f"PRD{i:04d}",
            "product_name": name,
            "category": category,
            "unit_price_usd": price,
            "unit_of_measure": random.choice(["each", "box", "pallet", "kg", "meter"]),
            "is_discontinued": "FALSE",
        })
    return rows


def gen_sales_orders(accounts, products, n=400, start_date=datetime(2025, 1, 1), end_date=datetime(2026, 6, 30)):
    rows = []
    span = (end_date - start_date).days
    for i in range(1, n + 1):
        acc = random.choice(accounts)
        prod = random.choice(products)
        qty = random.randint(1, 250)
        order_date = start_date + timedelta(days=random.randint(0, span))
        rows.append({
            "order_id": f"SO{i:06d}",
            "account_id": acc["account_id"],
            "product_id": prod["product_id"],
            "sales_rep": random.choice(REPS),
            "order_date": order_date.date().isoformat(),
            "quantity": qty,
            "unit_price_usd": prod["unit_price_usd"],
            "total_amount_usd": round(qty * prod["unit_price_usd"], 2),
            "order_status": random.choices(
                ["Completed", "Shipped", "Processing", "Cancelled"],
                weights=[60, 20, 15, 5])[0],
            "channel": random.choice(["Direct", "Distributor", "Online Portal"]),
        })
    return rows


def write_csv(path, rows):
    if not rows:
        return
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {path} ({len(rows)} rows)")


if __name__ == "__main__":
    accounts = gen_accounts(30)
    contacts = gen_contacts(accounts)
    products = gen_products()
    orders = gen_sales_orders(accounts, products, n=400)

    DATA_DIR.mkdir(exist_ok=True)
    write_csv(DATA_DIR / "accounts.csv", accounts)
    write_csv(DATA_DIR / "contacts.csv", contacts)
    write_csv(DATA_DIR / "products.csv", products)
    write_csv(DATA_DIR / "sales_orders_historical.csv", orders)
