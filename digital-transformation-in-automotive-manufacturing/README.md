# Digital Transformation in Automotive Manufacturing

A base project showing how a factory can replace paper records with connected data: digital production orders, machine sensor monitoring, maintenance alerts and an efficiency dashboard.

## How to run

1. Install Python 3.8 or newer.
2. Open a terminal in the project folder.
3. Run `python digital_factory.py`.
4. Choose 1 to add an order (for example, SUV and 100), 3 to run shifts, then 4, 5 and 6 to see results.

The database `factory.db` is created automatically. Delete it to start again. Option 6 creates `dashboard.html`, which opens in any web browser.

## Modules

| Module | Digital transformation idea |
|---|---|
| Production orders | Paperless planning and live order status |
| Shift simulation | IoT sensors on machines (simulated here) |
| Maintenance alerts | Condition-based maintenance using temperature and vibration limits |
| OEE report | Data-driven measurement of efficiency |
| HTML dashboard | Visibility for managers |

## Formulas

- Availability = run time / planned time
- Performance = (ideal minutes per vehicle x vehicles processed) / run time
- Quality = good vehicles / vehicles processed
- OEE = Availability x Performance x Quality

Stations faster than the slowest one show lower performance because they wait for it. If orders run out early, only the used part of the shift is counted.

## Limitations

Sensor readings, downtime and defects are randomly generated. Each vehicle passes all four stations in one shift. Maintenance alerts use fixed limits, not machine learning.

## Possible extensions

Real sensor input (MQTT), a web app (Flask), machine learning to predict failures, supply chain tracking.
