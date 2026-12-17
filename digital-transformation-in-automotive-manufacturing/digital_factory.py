"""Digital Transformation in Automotive Manufacturing (base project).

A small "digital factory": production orders, simulated machine sensors,
quality tracking, maintenance alerts and an efficiency (OEE) dashboard.

Run:  python digital_factory.py
Needs Python 3.8 or newer. No external libraries. All sensor data is simulated.
"""

import html
import random
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_FILE = BASE_DIR / "factory.db"

SHIFT_MINUTES = 480
MAX_TEMPERATURE = 80.0   # degrees C
MAX_VIBRATION = 7.0      # mm/s

# Station name and ideal minutes needed per vehicle, in production order.
STATIONS = [("Body Welding", 6.0), ("Painting", 7.0),
            ("Assembly", 8.0), ("Testing", 5.0)]

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (
    order_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    model     TEXT NOT NULL,
    quantity  INTEGER NOT NULL CHECK (quantity > 0),
    completed INTEGER NOT NULL DEFAULT 0,
    rejected  INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS shifts (
    shift_id INTEGER, station TEXT, downtime REAL, processed INTEGER,
    rejected INTEGER, ideal_minutes REAL,
    temperature REAL, vibration REAL, planned REAL,
    PRIMARY KEY (shift_id, station)
);
"""


def connect(db_file=DB_FILE):
    db = sqlite3.connect(db_file)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db


def add_order(db, model, quantity):
    model = str(model).strip()
    if not model:
        raise ValueError("Model name is required")
    quantity = int(quantity)
    if quantity <= 0:
        raise ValueError("Quantity must be more than zero")
    with db:
        db.execute("INSERT INTO orders (model, quantity) VALUES (?, ?)",
                   (model, quantity))


# ---------------------------------------------------------------- Simulation

def read_sensors(rng):
    """Stand-in for real IoT sensors. Occasionally produces a high reading."""
    temperature = rng.gauss(68, 7)
    vibration = rng.gauss(4.5, 1.3)
    return round(temperature, 1), round(max(vibration, 0), 1)


def run_shift(db, rng=random):
    """Build vehicles for one 8-hour shift and record what happened.

    Simplification: each vehicle passes all stations within the same shift,
    so output is limited by the slowest station.
    """
    orders = db.execute(
        "SELECT * FROM orders WHERE completed < quantity ORDER BY order_id"
    ).fetchall()
    if not orders:
        raise ValueError("No pending orders. Add an order first.")
    shift_id = db.execute(
        "SELECT COALESCE(MAX(shift_id), 0) + 1 FROM shifts").fetchone()[0]

    stations = {}
    for name, ideal in STATIONS:
        temperature, vibration = read_sensors(rng)
        downtime = rng.uniform(10, 40)
        if temperature > MAX_TEMPERATURE or vibration > MAX_VIBRATION:
            downtime += 60   # stop for inspection
        speed = rng.uniform(0.85, 0.98)
        stations[name] = {
            "ideal": ideal, "downtime": round(downtime, 1),
            "capacity": int((SHIFT_MINUTES - downtime) / ideal * speed),
            "temperature": temperature, "vibration": vibration,
            "processed": 0, "rejected": 0,
        }

    capacity = min(s["capacity"] for s in stations.values())
    built = 0
    with db:
        for order in orders:
            completed, rejected = order["completed"], order["rejected"]
            while completed < order["quantity"] and built < capacity:
                built += 1
                for station in stations.values():
                    station["processed"] += 1
                    if rng.random() < 0.008:   # defect found at this station
                        station["rejected"] += 1
                        rejected += 1
                        break
                else:
                    completed += 1
            db.execute(
                "UPDATE orders SET completed = ?, rejected = ? WHERE order_id = ?",
                (completed, rejected, order["order_id"]))
        # If orders run out early, count only the part of the shift that was used.
        used = built / capacity if capacity else 1
        for name, s in stations.items():
            db.execute("INSERT INTO shifts VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       (shift_id, name, s["downtime"] * used, s["processed"],
                        s["rejected"], s["ideal"], s["temperature"],
                        s["vibration"], SHIFT_MINUTES * used))
    return shift_id


# ------------------------------------------------------------------- Reports

def order_status(db):
    return [dict(r) for r in db.execute(
        """SELECT order_id, model, quantity, completed, rejected,
                  CASE WHEN completed >= quantity THEN 'DONE'
                       ELSE 'PENDING' END AS status
           FROM orders ORDER BY order_id""")]


def oee_report(db):
    """Overall Equipment Effectiveness = availability x performance x quality."""
    results = []
    for name, _ in STATIONS:
        row = db.execute(
            """SELECT SUM(planned) AS planned, SUM(downtime) AS downtime,
                      SUM(processed) AS processed, SUM(rejected) AS rejected,
                      SUM(processed * ideal_minutes) AS ideal_time
               FROM shifts WHERE station = ?""", (name,)).fetchone()
        if not row["planned"]:
            continue
        planned = row["planned"]
        run_time = planned - row["downtime"]
        availability = run_time / planned
        performance = row["ideal_time"] / run_time
        quality = (1 - row["rejected"] / row["processed"]
                   if row["processed"] else 0)
        results.append({
            "station": name,
            "availability_%": round(100 * availability, 1),
            "performance_%": round(100 * performance, 1),
            "quality_%": round(100 * quality, 1),
            "OEE_%": round(100 * availability * performance * quality, 1),
        })
    return results


def maintenance_alerts(db):
    """Stations whose latest sensor readings are above the safe limit."""
    alerts = []
    for r in db.execute(
            "SELECT * FROM shifts WHERE shift_id = "
            "(SELECT MAX(shift_id) FROM shifts)"):
        problems = []
        if r["temperature"] > MAX_TEMPERATURE:
            problems.append("high temperature")
        if r["vibration"] > MAX_VIBRATION:
            problems.append("high vibration")
        if problems:
            alerts.append({"station": r["station"],
                           "temperature_C": r["temperature"],
                           "vibration_mm_s": r["vibration"],
                           "action": "Inspect: " + " and ".join(problems)})
    return alerts


def print_table(rows, empty="No records found."):
    if not rows:
        print(empty)
        return
    headers = list(rows[0])
    widths = [max(len(h), *(len(str(r[h])) for r in rows)) for h in headers]
    print("  ".join(h.ljust(w) for h, w in zip(headers, widths)))
    print("  ".join("-" * w for w in widths))
    for row in rows:
        print("  ".join(str(row[h]).ljust(w) for h, w in zip(headers, widths)))


def html_table(title, rows, empty):
    if not rows:
        return f"<h2>{title}</h2><p>{empty}</p>"
    head = "".join(f"<th>{html.escape(h)}</th>" for h in rows[0])
    body = "".join(
        "<tr>" + "".join(f"<td>{html.escape(str(v))}</td>" for v in r.values())
        + "</tr>" for r in rows)
    return f"<h2>{title}</h2><table><tr>{head}</tr>{body}</table>"


def export_dashboard(db, path=BASE_DIR / "dashboard.html"):
    page = (
        "<!doctype html><meta charset='utf-8'><title>Factory dashboard</title>"
        "<style>body{font-family:sans-serif;margin:24px}"
        "table{border-collapse:collapse}"
        "td,th{border:1px solid #ccc;padding:6px 12px;text-align:left}"
        "th{background:#eef}</style>"
        "<h1>Digital Factory Dashboard (simulated data)</h1>"
        + html_table("Production orders", order_status(db), "No orders yet.")
        + html_table("Station efficiency", oee_report(db), "No shifts run yet.")
        + html_table("Maintenance alerts (latest shift)",
                     maintenance_alerts(db), "No alerts."))
    Path(path).write_text(page, encoding="utf-8")
    print(f"Dashboard saved to {path}")


# ---------------------------------------------------------------------- Menu

MENU = """
===== Digital Factory - Automotive Manufacturing =====
1. Add production order
2. View orders
3. Run one shift (simulate sensors and production)
4. Station efficiency (OEE)
5. Maintenance alerts
6. Export dashboard (HTML)
0. Exit
"""


def main():
    db = connect()
    while True:
        print(MENU)
        try:
            choice = input("Enter choice: ").strip()
            if choice == "0":
                break
            elif choice == "1":
                add_order(db, input("Vehicle model: "), input("Quantity: "))
                print("Order added.")
            elif choice == "2":
                print_table(order_status(db))
            elif choice == "3":
                print(f"Shift {run_shift(db)} completed.")
                print_table(order_status(db))
            elif choice == "4":
                print_table(oee_report(db), "No shifts run yet.")
            elif choice == "5":
                print_table(maintenance_alerts(db), "No alerts.")
            elif choice == "6":
                export_dashboard(db)
            else:
                print("Invalid choice.")
        except (EOFError, KeyboardInterrupt):
            break
        except (ValueError, OSError, sqlite3.Error) as error:
            print(f"Error: {error}")
    db.close()
    print("Goodbye.")


if __name__ == "__main__":
    main()
