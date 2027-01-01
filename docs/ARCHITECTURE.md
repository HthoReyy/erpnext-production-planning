# Architecture

How the `led_planning` app is built on ERPNext v16: layers, data model, the calculation of a plan, the life of a plan, deployment, permissions
and how duplicate orders are prevented. Diagram labels are in Vietnamese, the language of the app's users; the text around them explains them.
Business processes are in [BUSINESS_PROCESSES.md](BUSINESS_PROCESSES.md).

If GitHub does not finish drawing a diagram ("Unable to render rich display"), reload the page or open the picture of the same name in [diagrams/](diagrams).

## 1. Principles

1. **ERPNext keeps the documents.** The app does not change the Frappe or ERPNext core and never posts to the stock or accounting ledgers itself.
   From an approved plan it creates Purchase Orders and Work Orders as **drafts**; people review and submit them in ERPNext.
2. **Calculation is separate from data access.** `engine/` is plain Python and knows nothing about ERPNext, so it is tested without a database.
   `services/` reads and writes ERPNext.
3. **An approved plan does not change.** To change it, cancel it and make an amendment.
4. **Permissions are checked on the server**, not only by hiding buttons.
5. **Every number on the page has an explanation**, and every assumption is stated.

## 2. Layers

<!-- so-do: TK-01_kien_truc -->
```mermaid
flowchart TB
  user["Trình duyệt<br/>Nhân viên kế hoạch · Quản lý sản xuất · Mua hàng"]
  subgraph app["App led_planning"]
    page["Trang Bảng kế hoạch<br/>page/led_planner (JavaScript)"]
    api["api.py<br/>kiểm tra quyền, nhận và trả dữ liệu"]
    services["services/<br/>đọc và ghi ERPNext"]
    engine["engine/<br/>dự báo · tồn an toàn · lô · san tải · mua hàng · mô phỏng · giá thành"]
    doctypes["DocType<br/>LED Plan và 4 bảng con · LED Production Event"]
  end
  subgraph erp["ERPNext v16 trên Frappe v16"]
    master["Danh mục<br/>Item · BOM · Workstation · Supplier · Item Price · Pricing Rule · Holiday List"]
    docs["Chứng từ<br/>Sales Order · Purchase Order · Purchase Receipt · Work Order · Stock Entry"]
  end
  db[("MariaDB")]
  user --> page --> api --> services
  services --> engine
  services --> doctypes
  services -->|đọc| master
  services -->|đọc; tạo bản nháp| docs
  doctypes --> db
  master --> db
  docs --> db
```

| Layer | Files | Responsibility |
|---|---|---|
| User interface | `led_planning/page/led_planner/` | One page with six tabs: an overview and the five steps. It only shows data and sends requests |
| API | `api.py` | 19 whitelisted methods for the page. Each checks the permission on the plan before it reads or writes |
| Services | `services/demand.py`, `masters.py` | Read demand history, BOMs, machines, calendars, supplier prices, price breaks, on-time rates |
| | `services/plan.py` | Calculate a draft plan, in the order of section 4 |
| | `services/orders.py`, `links.py` | Create draft orders; keep the links right when an order is deleted, cancelled or amended |
| | `services/control.py` | Progress, breakdowns, the four responses, maintenance days |
| | `services/tracking.py`, `cost.py` | Compare a running period with the orders received; cost of each lot |
| Engine | `engine/forecasting.py`, `reconciliation.py` | PPC-WLS, Seasonal Naive, forecast errors, demand patterns |
| | `engine/production.py` | Safety stock, production quantity, lots, levelling to machine hours |
| | `engine/explosion.py`, `purchasing.py` | Multi-level BOM explosion, net requirements, supplier comparison |
| | `engine/capacity.py`, `costing.py` | Day-by-day simulation of breakdowns, the recommended response, cost variance by cause |

## 3. Data model

The app adds six DocTypes: `LED Plan` with four child tables, and `LED Production Event`.

<!-- so-do: TK-02_erd_ke_hoach -->
```mermaid
erDiagram
  LED_PLAN ||--|{ LED_PLAN_ITEM : "sản phẩm"
  LED_PLAN ||--|{ LED_PLAN_DAY : "từng ngày"
  LED_PLAN ||--|{ LED_PLAN_LOT : "lô sản xuất"
  LED_PLAN ||--o{ LED_PLAN_MATERIAL : "lần giao vật tư"
  LED_PLAN ||--o{ LED_PRODUCTION_EVENT : "sự cố"
  LED_PLAN |o--o| LED_PLAN : "sửa đổi từ"
  LED_PLAN_ITEM }o--|| ITEM : "sản phẩm"
  LED_PLAN_ITEM }o--|| BOM : "định mức"
  LED_PLAN_LOT |o--o| WORK_ORDER : "mỗi lô một lệnh"
  LED_PLAN_MATERIAL }o--|| ITEM : "vật tư"
  LED_PLAN_MATERIAL }o--o| SUPPLIER : "nhà cung cấp"
  LED_PLAN_MATERIAL }o--o| PURCHASE_ORDER : "gom theo ngày đặt và nhà cung cấp"
  LED_PRODUCTION_EVENT }o--o| WORKSTATION : "máy"
  LED_PLAN {
    string plan_name
    date plan_date
    date from_date
    date to_date
    string forecast_method
    string safety_method
    percent service_level
    percent holding_rate
    percent min_on_time
    percent overtime_premium
    int docstatus "0 nháp, 1 duyệt, 2 hủy"
    check closed
  }
  LED_PLAN_ITEM {
    float forecast_qty
    float opening_stock
    float safety_stock
    float production_qty
    string demand_pattern
    percent wape_ppc_p "sai số 14 ngày"
    currency std_total "giá thành chuẩn"
  }
  LED_PLAN_DAY {
    date date
    float forecast_qty
    float production_qty
    float projected_stock
  }
  LED_PLAN_LOT {
    string lot
    float qty
    date sale_date
    date start_date
    date end_date
    date expected_finish
    json schedule "số lượng từng ngày"
    text replaced_orders "các lệnh đã hủy trước đó"
  }
  LED_PLAN_MATERIAL {
    date required_by
    float gross_qty
    float net_qty
    float order_qty
    currency rate
    date order_date
    date receipt_date
    percent on_time
    text replaced_orders "các đơn đã hủy trước đó"
  }
  LED_PRODUCTION_EVENT {
    string kind
    date from_date
    date to_date
    string response
    int late_lots
    currency extra_cost
  }
```

The app adds **one** field to an ERPNext DocType: `Supplier.on_time_rate`, the on-time delivery rate entered by hand.

| ERPNext DocType | The app reads it for | The app writes |
|---|---|---|
| Sales Order | Ordered quantity by delivery date, as demand history | Nothing |
| Item, BOM, Workstation, Holiday List | Bill of materials, operations, machine hours, rates, working calendar, material safety stock, minimum order quantity | Nothing |
| Item Price, Pricing Rule, Supplier | Supplier prices, lead times, price breaks, reliability | Nothing |
| Bin | Stock of materials and finished goods | Nothing |
| Purchase Receipt | On-time delivery over the last 365 days | Nothing |
| Purchase Order | Whether an order is still live, how much was received | Drafts |
| Work Order | Progress, process loss | Drafts; the finish date and overtime cost of orders that are **still drafts** |
| Stock Entry | Quantity and value of materials used, operating cost, additional cost | Nothing |

The ERPNext masters and documents the app uses are drawn in [BUSINESS_PROCESSES.md, section 4](BUSINESS_PROCESSES.md#4-erpnext-data-used-by-the-app).

## 4. Calculating a plan

<!-- so-do: TK-03_trinh_tu_tinh_ke_hoach -->
```mermaid
sequenceDiagram
  actor P as Nhân viên kế hoạch
  participant A as api.py
  participant S as services/plan.py
  participant E as engine/
  participant ERP as ERPNext
  P->>A: Tạo và tính
  A->>A: kiểm tra quyền ghi
  A->>S: calculate(plan)
  S->>ERP: Sales Order đến hôm trước ngày lập
  S->>E: forecasting.run
  E-->>S: dự báo từng ngày, sai số, kiểu nhu cầu
  S->>ERP: BOM, giờ máy, đơn giá
  S->>E: costing.standard
  E-->>S: giá thành chuẩn
  S->>E: safety_stock, plan_lots
  S->>S: cộng giờ máy của các kế hoạch đã duyệt khác
  S->>E: reach, level (san tải)
  E-->>S: lô, sản lượng từng ngày, giờ máy còn thiếu
  S->>ERP: tồn vật tư, báo giá, bậc giá, độ đúng hẹn
  S->>E: requirements, compare
  E-->>S: lượng mua, nhà cung cấp, ngày đặt
  S-->>A: kế hoạch nháp đã điền
  A->>ERP: lưu LED Plan
  A-->>P: trang Tổng quan
```

- The forecast uses only data **before the plan date**. PPC-WLS needs at least 621 days of history; with less, the plan uses Seasonal Naive.
- A recalculation keeps the choices people made: an opening stock entered by hand and a supplier chosen by hand.
- The result is stored in the document. Opening the page reads the stored numbers and does not recalculate. Only step 4, step 5 and the comparison
  with orders received are computed from the progress at the moment the page opens.

## 5. Life of a plan

<!-- so-do: TK-04_trang_thai_ke_hoach -->
```mermaid
stateDiagram-v2
  [*] --> Nhap: Tạo và tính
  Nhap --> Nhap: Tính lại, sửa tồn đầu kỳ, đổi nhà cung cấp
  Nhap --> DaDuyet: Quản lý duyệt (Submit), khi số liệu còn mới
  DaDuyet --> DaDuyet: Tạo đơn nháp, ghi sự cố, theo dõi
  DaDuyet --> DaDong: Hết kỳ, từ đây chỉ xem
  DaDong --> DaDuyet: Mở lại, khi không trùng kỳ
  DaDuyet --> DaHuy: Hủy, khi không còn đơn đã gửi. Đơn nháp bị xóa theo
  DaHuy --> Nhap: Lập bản sửa đổi (Amend)
  DaDong --> [*]
  Nhap: Nháp
  DaDuyet: Đã duyệt
  DaDong: Đã đóng
  DaHuy: Đã hủy
```

State labels: *Nháp* draft, *Đã duyệt* approved, *Đã đóng* closed, *Đã hủy* cancelled.

Approval is refused when the plan has not been calculated, a material has no supplier, its dates overlap an approved plan that is still open, or its numbers are out of date.
To know whether the numbers are still current, `outdated()` in `services/plan.py` recalculates the plan in memory and compares the lots and material lines with the stored ones;
if they differ, the planner must press **Recalculate**.

A closed plan is read-only. The server checks this in one place, `check_running()` of `LED Plan`, for order creation and for every change of a production event,
from the page or from the form. Cancelling a plan deletes its draft orders; it is refused while the plan has submitted orders.

## 6. No duplicate orders

Two people may press **Create draft Purchase Orders** at the same moment, or one person may press it twice.

1. The order functions read the plan, its child rows and the status of linked orders with a locking read (`frappe.get_doc(..., for_update=True)`,
   that is `SELECT … FOR UPDATE`), in `_locked()` of `services/orders.py`.
2. They create orders only for the lots or deliveries that have no live order yet.

The locking read matters: a plain read in a transaction shows the rows as they were at the first read of that request, so it may not see an order
that another person has just created. MariaDB from 11.6 refuses such a stale locked read (error 1020); the function then rolls back and tries again,
which is safe because nothing has been written at that point.

The result: two clicks, or two people, still give exactly one order per need; the second request receives 0 orders. A deleted draft can be created again
from the plan; an amended order replaces the cancelled one in the plan. Each lot and each delivery remembers its cancelled orders (`replaced_orders`),
so amending an old order is refused when another live order already covers the same need.

The sequence is drawn in [BUSINESS_PROCESSES.md, SD-16](BUSINESS_PROCESSES.md#sd-16-two-people-create-draft-orders-at-once). Two checks run it against a real site:
[tests/concurrency/late_reader.py](../tests/concurrency/late_reader.py) (the late reader, inside the database) and
[tests/concurrency/two_people.py](../tests/concurrency/two_people.py) (four signed-in HTTP sessions pressing the buttons together).

## 7. Disruption simulation

`engine/capacity.py` walks day by day from today until every lot is finished, at most 180 days after the due date of the last lot:

1. Hours of each machine on that day, less breakdowns, maintenance and missing staff.
2. Lots in order of their due date. Each operation makes only what all earlier operations have finished; the LED module and the driver run in parallel.
3. Work that does not fit moves to a machine of the same type or to overtime, depending on the response, within half of the machine's regular hours a day and 40 hours a month.

The same event is simulated four times: do nothing, same-type machine, overtime, both. The recommended response has the fewest lots that miss their sales week,
then the fewest days late, then the lowest cost. Every approved open plan shares the machines, so they are simulated together.

## 8. Permissions

| Permission | LED Production Planner | LED Production Manager | Purchase User / Manager | Manufacturing User / Manager |
|---|---|---|---|---|
| Read LED Plan | Yes | Yes | Yes | Yes |
| Create, edit, calculate, delete a draft | Yes | Yes | | |
| Approve, cancel | | Yes | | |
| Record and remove production events | | Yes | | |
| Create draft Purchase Orders | By the ERPNext permission to create a Purchase Order | | | |
| Create draft Work Orders | By the ERPNext permission to create a Work Order | | | |

Approval is the Frappe **Submit** permission on `LED Plan`. Demo accounts: `kehoach@led.example` (planner), `quanly@led.example` (manager), `muahang@led.example` (buyer).

## 9. Deployment of the demo

<!-- so-do: TK-05_trien_khai_docker -->
```mermaid
flowchart LR
  browser["Trình duyệt<br/>localhost:18511"] --> web
  subgraph compose["docker compose"]
    web["app<br/>frappe/erpnext:v16.54.0 + LightGBM, NumPy, SciPy"]
    maria[("db<br/>MariaDB 11.8")]
    redis["redis<br/>Redis 7"]
    web --> maria
    web --> redis
  end
  repo["Thư mục của repo<br/>(chỉ đọc)"] -.-> web
```

- The app's code is not copied into the image: `compose.yaml` mounts the repository read-only, so `git pull` and a restart are enough to run new code.
- On the first start `scripts/demo_site.py serve` creates the site and loads the demo data. Later starts open at once.
- The port is published on `127.0.0.1` only. This is a demo, **not** a production setup: a single-process web server, no background scheduler or email,
  no HTTPS and no backups.

| Component | Version |
|---|---|
| ERPNext image | `frappe/erpnext:v16.54.0` ([docker/Dockerfile](../docker/Dockerfile)) |
| MariaDB / Redis | 11.8 / 7 ([compose.yaml](../compose.yaml)) |
| Python | 3.14 or later ([pyproject.toml](../custom_apps/led_planning/pyproject.toml)) |
| LightGBM / NumPy / SciPy | 4.7.0 / 2.5.5 / 1.18.1 ([docker/requirements.txt](../docker/requirements.txt)) |

## 10. Key design decisions

| Decision | Reason | Trade-off |
|---|---|---|
| An ERPNext app, not a separate program | Reuses the masters, documents, permissions, stock and costing that ERPNext already has | Tied to version 16 |
| One `LED Plan` document for all five steps | One approval, one place to trace decisions | The document has many child rows |
| Lot = sales week × product = one Work Order with a multi-level BOM | The whole cost of a lot sits on one document | Sub-assemblies are not shared between lots |
| Results are frozen in the document, not recalculated on opening | Approved numbers do not move when source data changes | New numbers need an explicit recalculation |
| Levelling and supplier choice by rules, not by an optimiser | Every step can be explained to the user | The result may not be the cheapest possible |
| No Material Request | Approving the plan replaces that step | A company that needs a separate purchase request step must add it |
