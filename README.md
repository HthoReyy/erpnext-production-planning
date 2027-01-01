# ERPNext Production Planning

A custom app for **ERPNext v16** that plans one quarter of production for an LED lighting manufacturer, from sales history to
purchase orders, work orders and the actual cost of each lot. It runs inside ERPNext and works with its standard documents:
Sales Order, BOM, Workstation, Supplier, Pricing Rule, Purchase Order, Purchase Receipt, Work Order, Job Card and Stock Entry.

The company and all its data are invented (see [Limitations](#limitations)). The user interface is in Vietnamese.

## What it does

| Area | What the app does |
|---|---|
| **Purchasing** | Explodes multi-level BOMs into net material requirements by need date, rounds order quantities to the minimum order and pack size, and buys up to a price break only when it is cheaper after the holding cost of the extra units. It compares suppliers by price, lead time and on-time rate, measured from Purchase Receipts of the last 365 days, then creates **draft** Purchase Orders, one per supplier and order date. |
| **Inventory** | Computes finished-goods safety stock from forecast errors for a chosen service level, uses the stock still free after earlier plans, and projects the stock of every day of the period. |
| **BOM and routing** | Reads multi-level BOMs and their operations; sub-assemblies (LED module, driver) run in parallel before final assembly. |
| **Production** | Builds weekly production lots, levels them to the regular hours of each machine, moves work earlier when holding stock is cheaper than overtime, and creates **draft** Work Orders, one per lot. |
| **Production control** | Simulates a breakdown, maintenance or missing staff day by day, compares four responses (do nothing, same-type machine, overtime, both) and recommends the one with the fewest lots that miss their sales week. |
| **Costing** | Freezes a standard cost at planning time and splits the actual cost of each lot, read from Work Orders, Job Cards and Stock Entries, into five causes that add up exactly: material price, material quantity, process loss, labour and machine hours, overtime and extra costs. |
| **Forecasting** | Forecasts daily demand from submitted Sales Orders with PPC-WLS, with Seasonal Naive as the baseline (see [Forecasting](#forecasting)). |

One `LED Plan` document holds the whole plan. A planner calculates it, a production manager approves it (the Frappe *Submit* permission),
and from then on it does not change: an amendment is made instead. Generated orders are always drafts, so people review and submit them in ERPNext.
Permissions are checked on the server, and two people pressing the same button at the same moment still get one order per need.

| Plan overview | Supplier comparison for one delivery |
|---|---|
| ![Plan overview: forecast, production, materials to buy, standard cost, timeline and warnings](docs/images/plan-overview.png) | ![Supplier comparison: price, quantity, lead time, on-time rate and the rule that chose the supplier](docs/images/supplier-comparison.png) |

![Cost of one lot against its standard, split into five causes and by material](docs/images/lot-cost-variance.png)

*Lot cost against the standard: five causes, then price and quantity variance by material. The red numbers are the callouts of the user guide.*

## Architecture

![Architecture: browser, the planner page, api.py, services, engine and DocTypes of led_planning, on ERPNext v16 and MariaDB](docs/diagrams/TK-01_kien_truc.svg)

- `engine/` is pure Python (NumPy, SciPy, LightGBM) with no Frappe dependency, so the calculations are tested without a database.
- `services/` reads ERPNext masters and documents and writes the plan and the draft orders; `api.py` checks permissions for every call of the page.
- The app adds six DocTypes (`LED Plan` with four child tables, `LED Production Event`) and one custom field, `Supplier.on_time_rate`. It does not change the ERPNext core.

Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) (layers, data model, calculation sequence, plan states, duplicate-order prevention, permissions, deployment).

## Business process

![BPMN overview of quarterly production planning](docs/bpmn/QT-00_tong_quan.svg)

Forecast → production quantity and lots → materials and suppliers → approval → purchasing and production in ERPNext → production control → lot cost and period close.
Eleven BPMN 2.0 diagrams and the system's activity and sequence diagrams: [docs/BUSINESS_PROCESSES.md](docs/BUSINESS_PROCESSES.md).

## Run the demo with Docker

Needs Docker with Compose v2 (Docker Desktop on Windows or macOS), about 10 GB of free disk and at least 4 GB of RAM for Docker.

```sh
git clone https://github.com/HthoReyy/erpnext-production-planning.git
cd erpnext-production-planning
docker compose up -d
docker compose logs -f app
```

The first start builds the image, creates the site and loads the demo data; this takes several minutes. When the log shows
`Sẵn sàng: http://localhost:18511` ("ready"), open <http://localhost:18511> and choose **Bảng kế hoạch** (planner) in the left menu.

| Account | Role |
|---|---|
| `kehoach@led.example` | Planner: creates and calculates plans |
| `quanly@led.example` | Production manager: approves, handles disruptions |
| `muahang@led.example` | Buyer: creates Purchase Orders |

The password of every demo account is `LedPlan@2026`. It is public and meant only for this local demo: the port is published on `127.0.0.1` only.
To choose another port or password, create a `.env` file beside `compose.yaml` **before the first start** with `LED_PORT=...` and `LED_DEMO_PASSWORD=...`.

| Task | Command |
|---|---|
| Stop, keeping the data | `docker compose stop` |
| Start again | `docker compose up -d` |
| Restore the demo data after trying things | `docker compose exec app demo restore demo` |
| Rebuild the plans for today's date | `docker compose exec app demo today` |
| Remove the demo and its data | `docker compose down -v` |

The demo has a running quarter, an approved one and a draft, dated from the day the data was loaded. After a few weeks, run `demo today`,
otherwise unfinished lots show as late. To get the same data on every start instead, put `LED_DEMO_TODAY=2026-12-25` in `.env` before the first start:
the demo then runs as if that day had just begun, and its clock moves on from there.

The Docker setup is a demo, not a production deployment: a single-process web server, no scheduler or email, no HTTPS and no backups.

## Tests

```sh
docker compose exec app demo test engine    # algorithm tests, no site needed
docker compose exec app demo test           # site tests on the demo site, each one rolled back
```

Some site tests need a quarter that is well under way: finished lots, demand recorded until yesterday, a price rise in its second month.
Because the demo data is built around the day it is loaded, those tests would pass or fail with the calendar. The CI therefore runs the demo
with `LED_DEMO_TODAY=2026-12-25`; the tests themselves are unchanged. Set the same value in `.env` before the first start to reproduce it.

| Suite | Tests | Result of the run for this repository |
|---|---|---|
| Algorithms, `led_planning.tests.test_engine` | 53 | **53 passed** on 2027-01-01, Python 3.14.2, outside Docker |
| Site, `led_planning.tests.test_site` | 41 | **41 passed** on GitHub Actions on 2027-01-01, in Docker with the fixed day (Frappe 16.55.2, ERPNext 16.54.0, MariaDB 11.8.10) |
| Concurrency, [tests/concurrency/](tests/concurrency) | 2 checks | **Both passed** in the same run: no order created twice by the late reader; two people pressing together got 16 Purchase Orders and 39 Work Orders, one per need |

The workflow [.github/workflows/demo.yml](.github/workflows/demo.yml) builds the Docker demo on a clean machine for every push to `main`, signs in,
opens the plans, and runs both test suites and the two concurrency checks: a late reader inside the database, and four signed-in HTTP sessions
pressing *Create draft orders* at the same moment.

## Forecasting

- **PPC-WLS** is the main method. Four pooled LightGBM Poisson models forecast blocks of 1, 7, 14 and 28 days; twelve calibration origins give the
  error variance of each of the 35 forecasts; a constrained weighted least-squares projection joins them into one daily path that agrees with the
  7-, 14- and 28-day totals. The method follows Van, Dang and Tran, *Decision-Aware Temporal Forecast Reconciliation for Inventory Replenishment*; this repository
  holds only the implementation ([engine/forecasting.py](custom_apps/led_planning/led_planning/engine/forecasting.py),
  [engine/reconciliation.py](custom_apps/led_planning/led_planning/engine/reconciliation.py)). It needs at least 621 days of history.
- **Seasonal Naive** (repeat the last seven days) is the baseline, and the fallback when the history is shorter.
- Every forecast uses only data from before the plan date. For each product the page shows the error (WAPE) of **both** methods on the last 84 known days,
  says which one was closer, and classifies the demand pattern (smooth, erratic, intermittent, lumpy).

**PPC-WLS is not always better.** On the demo history, the 14-day demand WAPE of the last 84 known days before two plan dates was:

| Product | Demand pattern | Plan of 2026-10-01: PPC-WLS / Seasonal Naive | Plan of 2027-01-01: PPC-WLS / Seasonal Naive |
|---|---|---|---|
| LED Downlight 9W | Smooth | **16.4%** / 18.7% | **15.7%** / 26.1% |
| LED Downlight 12W | Erratic | 20.3% / **18.8%** | 21.5% / **18.0%** |
| LED Industrial Custom | Lumpy (made to order for projects) | 191.2% / **101.6%** | 137.6% / **84.5%** |

PPC-WLS was closer only for the smooth product. For the lumpy, project-driven product both methods are poor and PPC-WLS is clearly worse;
the page warns that single days cannot be forecast for such a product and that it should be planned from weekly and period totals.
These numbers come from invented data and say nothing about real demand.

## Limitations

- **Invented data.** The company, products, prices, suppliers, machines and the sales history since January 2024 are synthetic, generated with a fixed seed
  ([demo/synthetic_demand.py](custom_apps/led_planning/led_planning/demo/synthetic_demand.py)). No real company's data was used.
- **Not used in operation.** The app has not been tried in a real company. Levelling and supplier choice are explainable rules, not an optimiser.
- The demo covers three products. Material Requests, invoices, payments, overhead allocation and accounting entries are out of scope.

## Repository layout

```text
custom_apps/led_planning/   the ERPNext app: engine/, services/, api.py, DocTypes, the planner page, tests, demo data
docker/, compose.yaml       the Docker demo
scripts/demo_site.py        creates, seeds, tests, saves and restores the demo site
scripts/bpmn/               generates the BPMN files in docs/bpmn/
scripts/diagrams.py         exports the Mermaid diagrams of docs/ to docs/diagrams/
tests/concurrency/          the two no-duplicate-order checks
docs/                       architecture, business processes, BPMN, diagrams, screenshots
```

## How it was built

This is a two-person team project.

- **Dang Huu Tho** came up with the idea and shaped the product: the architecture, the business processes, and what the system does
  for planners, production managers and buyers, and how it helps them.
- **My teammate** developed the PPC-WLS forecasting algorithm, was responsible for testing, and wrote the project report (not part of this repository).

The code was written with [Claude Code](https://claude.com/claude-code), Anthropic's AI coding assistant.

## License

[MIT](LICENSE). The license covers this code. The PPC-WLS method comes from the paper cited in [Forecasting](#forecasting).
