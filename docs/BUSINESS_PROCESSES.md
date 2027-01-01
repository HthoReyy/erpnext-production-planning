# Business processes

The business side of the app: eleven BPMN 2.0 processes, then activity and sequence diagrams of how the **system** handles documents,
purchasing and production, and the ERPNext data it relies on. Diagram labels are in Vietnamese, the language of the app's users.
The technical design is in [ARCHITECTURE.md](ARCHITECTURE.md).

The processes are drawn from the source code and the demo data, not from a survey of a real company.
If GitHub does not finish drawing a Mermaid diagram, reload the page or open the picture of the same name in [diagrams/](diagrams).

## 1. Overview

![QT-00 overview of quarterly production planning](bpmn/QT-00_tong_quan.svg)

One quarter is planned in five steps, each answering one question:

1. **How much will we sell?** A daily forecast for every product, by PPC-WLS or Seasonal Naive, with its measured error.
2. **How much do we make, and when?** Safety stock, weekly production lots, levelled to the regular hours of the machines.
3. **What do we buy, from whom, and when?** Multi-level BOM explosion, net requirements, order quantity, price breaks and supplier choice.
4. **What if a machine breaks down?** Four responses simulated day by day, with the one that misses the fewest sales weeks recommended.
5. **What did a lot really cost?** Actual cost against a standard frozen at planning time, split into five causes.

The production manager approves the plan once. From the approved plan the buyer creates draft Purchase Orders and the planner creates draft Work Orders;
people review and submit them in ERPNext.

## 2. The BPMN processes

Each link opens the process document (in Vietnamese): the diagram, a process sheet, the steps with their rules and documents, test cases on the demo data,
an analysis of hand-offs and waiting points, and the assumptions. The `.bpmn` files open in [demo.bpmn.io](https://demo.bpmn.io) or Camunda Modeler.
How to read the symbols: [bpmn/README.md](bpmn/README.md#how-to-read-them).

| Code | Process | Purpose | In scope | Out of scope |
|---|---|---|---|---|
| [QT-00](bpmn/QT-00_tong_quan.md) | Quarterly production planning, overview | Answer the five questions for the coming sales period | From sales history to the period close | Sales, delivery, customer service, receivables |
| [QT-01](bpmn/QT-01_du_bao_ban.md) | Sales forecast | How much will sell each day and in the period, and how wrong the forecast tends to be | Demand history, forecast, error, demand pattern | Recording sales orders, forecasts per customer, price forecasts |
| [QT-02](bpmn/QT-02_san_luong_va_lo.md) | Production quantity, safety stock and lots | How much to make, on which day, on which machine with free hours | Opening stock, finished-goods safety stock, weekly lots, levelling | Minute-level scheduling, changeover sequencing |
| [QT-03](bpmn/QT-03_vat_tu_va_nha_cung_cap.md) | Materials and supplier choice | What to buy, how much, from whom, and the order date that is in time for each lot | Material requirements, order quantity, supplier comparison | Price negotiation, supplier audits, framework contracts |
| [QT-04](bpmn/QT-04_duyet_ke_hoach.md) | Plan approval | Freeze one set of numbers for purchasing and production | Review, decision, approval checks | Multi-level or budget approval |
| [QT-05](bpmn/QT-05_mua_vat_tu.md) | Purchasing materials | Turn the purchase plan into real orders and have the materials before the lot starts | Create, check and submit Purchase Orders, receive goods | Material Request, invoices, payment, returns |
| [QT-06](bpmn/QT-06_san_xuat_lo.md) | Producing one lot | Finish each lot before its sales week and record the real hours, materials and losses | Work Order, Job Cards, manufacture entry, final test | Material transfer per operation, serial numbers, delivery |
| [QT-07](bpmn/QT-07_dieu_hanh_su_co.md) | Breakdown or maintenance | Choose the response that misses the fewest sales weeks, at a known cost | Breakdowns, missing staff, overtime, planned maintenance | Machine repair, time attendance, payroll |
| [QT-08](bpmn/QT-08_theo_doi_ky.md) | Following a running period | See early when sales depart from the forecast, to make more or less | Forecast against orders received, new forecast, recommendation | Tracking deliveries and real finished-goods stock |
| [QT-09](bpmn/QT-09_gia_thanh_lo.md) | Lot cost and period close | What each lot cost against the standard, and why | Direct lot cost: materials, labour and machine hours, overtime, losses | Overhead allocation, prices, margins, accounting entries |
| [QT-10](bpmn/QT-10_sua_doi_ke_hoach.md) | Amending an approved plan | Change an approved plan and keep the old one for comparison | Cancel, amend, approve again | Negotiating cancellations with suppliers |

## 3. How the system handles documents, purchasing and production

### SD-04 Document flow

Where each document comes from, which button creates it, and where it is used next. Blue boxes are documents the process creates;
*Hóa đơn mua hàng* (purchase invoice) is outside the scope.

<!-- so-do: SD-04_luong_chung_tu -->
```mermaid
flowchart TB
  SO["Đơn bán hàng<br/><i>có sẵn, chỉ đọc</i>"]
  PL["<b>Kế hoạch LED</b><br/>Nháp → Đã duyệt"]
  PO["<b>Đơn mua hàng</b><br/>một đơn cho mỗi nhà cung cấp và ngày đặt"]
  PR["<b>Biên nhận mua hàng</b><br/>vật tư vào kho Stores"]
  PI["Hóa đơn mua hàng<br/><i>ngoài phạm vi</i>"]
  WO["<b>Lệnh sản xuất</b><br/>một lệnh cho mỗi lô"]
  JC["<b>Thẻ công việc</b><br/>một thẻ cho mỗi công đoạn"]
  SE["<b>Bút toán tồn kho</b>, loại Sản xuất<br/>trừ vật tư, nhập thành phẩm"]
  EV["<b>Sự cố sản xuất</b>"]
  C["Bước 5. Giá thành lô"]
  D["Bước 4. Điều hành"]
  T["Kỳ này đến nay"]
  SO -->|"Kế hoạch mới → Tạo và tính"| PL
  PL -->|"Mua hàng: Tạo Đơn mua hàng nháp"| PO
  PL -->|"Kế hoạch: Tạo Lệnh sản xuất nháp"| WO
  PO -->|"Gửi, rồi Tạo → Biên nhận mua hàng"| PR
  PO -.-> PI
  PR -->|"vật tư có trong kho"| SE
  WO -->|"Gửi: tự sinh thẻ"| JC
  JC -->|"giờ, số đạt, số hỏng"| SE
  WO -->|"Hoàn thành"| SE
  EV -->|"đổi ngày xong, chi phí tăng ca<br/>của lệnh còn nháp"| WO
  D -->|"Áp dụng"| EV
  PR -->|"giao đúng hẹn hay trễ"| PL
  WO -->|"số đã làm"| D
  WO -->|"số đã làm"| T
  SO -->|"số đã đặt trong kỳ"| T
  SE -->|"chi phí thực tế"| C
  PL -->|"giá chuẩn"| C
  classDef made fill:#e7f1ff,stroke:#1c6dd0
  class PL,PO,PR,WO,JC,SE,EV made
```

### SD-08 Supplier choice

For **one delivery** of one material. It is a rule, not a global optimisation: order date = need date − lead time; the quantity is rounded to the minimum
order and the pack size; buying up to the next price break is chosen when it is cheaper even after the holding cost of the extra units. Then a supplier
chosen by hand wins; otherwise the cheapest supplier that is in time and at least 90% on time; otherwise the cheapest one in time; otherwise the earliest.

<!-- so-do: SD-08_hoat_dong_chon_nha_cung_cap -->
```mermaid
flowchart TB
  classDef dot fill:#000,stroke:#000,color:#000
  classDef link fill:#fff,stroke:#333,stroke-dasharray:3 2

  s((" ")):::dot --> a1("Lấy mọi báo giá còn hiệu lực<br/>của nhà cung cấp đang hoạt động")
  a1 --> d0{"Có báo giá nào?"}
  d0 -->|"Không"| x("Chưa có nhà cung cấp:<br/>không duyệt được kế hoạch") --> e0(((" ")))
  d0 -->|"Có"| a2("Ngày đặt = ngày cần − thời gian giao,<br/>không sớm hơn ngày lập")
  a2 --> a3("Làm tròn lượng đặt theo<br/>lượng tối thiểu và quy cách đóng gói")
  a3 --> d1{"Mua lên bậc giá kế tiếp<br/>rẻ hơn, kể cả chi phí<br/>giữ phần thừa?"}
  d1 -->|"Có"| a4("Mua lên bậc") --> A1((A)):::link
  d1 -->|"Không"| a5("Giữ lượng vừa đủ") --> A1
  A2((A)):::link --> d2{"Có người dùng<br/>chọn tay?"}
  d2 -->|"Có"| r0("Dùng nơi được chọn:<br/><i>Người dùng chọn</i>")
  d2 -->|"Không"| d3{"Có nơi giao kịp và<br/>đúng hẹn từ 90%?"}
  d3 -->|"Có"| r1("Lấy nơi rẻ nhất:<br/><i>Rẻ nhất mà kịp hạn</i>")
  d3 -->|"Không"| d4{"Có nơi giao kịp?"}
  d4 -->|"Có"| r2("Lấy nơi rẻ nhất trong đó:<br/><i>Kịp nhưng hay giao trễ</i>")
  d4 -->|"Không"| r3("Lấy nơi giao sớm nhất:<br/><i>Trễ</i>")
  r0 & r1 & r2 & r3 --> e1(((" ")))
```

### SD-10 Purchasing and receiving materials

Colours show who acts: **green** the buyer, **grey** the system, **orange** the supplier.

<!-- so-do: SD-10_hoat_dong_mua_va_nhan -->
```mermaid
flowchart TB
  classDef dot fill:#000,stroke:#000,color:#000
  classDef bar fill:#000,stroke:#000,color:#000
  classDef link fill:#fff,stroke:#333,stroke-dasharray:3 2
  classDef kh fill:#e7f1ff,stroke:#1c6dd0,color:#111
  classDef ql fill:#fff3e0,stroke:#d9822b,color:#111
  classDef mh fill:#e8f7ec,stroke:#2e8b57,color:#111
  classDef ht fill:#f3f3f3,stroke:#777,color:#111

  s((" ")):::dot --> b1("Bấm Tạo Đơn mua hàng nháp"):::mh
  b1 --> h1("Gom các đợt giao cùng nhà cung cấp<br/>và ngày đặt, bỏ đợt đã có đơn"):::ht
  h1 --> b2("Mở đơn đến ngày đặt, kiểm tra<br/>lượng, giá, ngày giao"):::mh --> d1{"Đúng?"}:::mh
  d1 -->|"Chưa"| b3("Sửa đơn, hoặc xóa đơn nháp<br/>rồi tạo lại từ kế hoạch"):::mh --> b2
  d1 -->|"Rồi"| b4("Gửi đơn"):::mh --> A1((A)):::link
  A2((A)):::link --> n1("Giao hàng"):::ql
  n1 --> b6("Tạo Biên nhận mua hàng, nhập số<br/>được chấp nhận và số bị từ chối"):::mh --> b7("Gửi biên nhận"):::mh
  b7 --> h2("Tăng tồn kho Stores,<br/>cập nhật lượng đã nhận"):::ht --> d2{"Đã nhận đủ?"}:::ht
  d2 -->|"Chưa"| n1
  d2 -->|"Rồi"| h3("Tính lại tỷ lệ đúng hẹn khi<br/>lập hoặc tính kế hoạch sau"):::ht --> e(((" ")))
```

### SD-11 Producing one lot

Submitting the Work Order creates five Job Cards. The LED module and the driver are assembled in parallel, then final assembly, electrical test and packing.
Only good units are entered; ERPNext computes the process loss. ERPNext does not force the order of the Job Cards; the order shown is the routing that the simulation uses.

<!-- so-do: SD-11_hoat_dong_san_xuat_lo -->
```mermaid
flowchart TB
  classDef dot fill:#000,stroke:#000,color:#000
  classDef link fill:#fff,stroke:#333,stroke-dasharray:3 2
  classDef bar fill:#000,stroke:#000,color:#000
  s((" ")):::dot --> a1("Mở Lệnh sản xuất nháp của lô,<br/>kiểm tra số lượng, ngày, vật tư")
  a1 --> a2("Gửi lệnh: hệ thống tạo năm Thẻ công việc")
  a2 --> f["───"]:::bar
  f --> j1("Lắp module LED") --> k["───"]:::bar
  f --> j2("Lắp bộ nguồn") --> k
  k --> j3("Lắp ráp cuối") --> j4("Kiểm tra điện") --> A1((A)):::link
  A2((A)):::link --> d1{"Có sản phẩm<br/>hỏng?"}
  d1 -->|"Có"| h("Chỉ nhập số đạt,<br/>ERPNext tự tính Số lượng Lỗ") --> j5
  d1 -->|"Không"| j5("Đóng gói")
  j5 --> a3("Lệnh sản xuất: bấm Hoàn thành,<br/>nhập số lượng")
  a3 --> a4("Kiểm tra vật tư đã dùng,<br/>thêm chi phí tăng ca nếu có")
  a4 --> a5("Gửi Bút toán tồn kho: trừ vật tư ở Stores,<br/>nhập thành phẩm vào Finished Goods")
  a5 --> d2{"Đã đủ số lượng?"}
  d2 -->|"Chưa"| a3
  d2 -->|"Rồi"| a6("Lệnh thành Đã hoàn thành,<br/>bước 4 và bước 5 đọc số thật") --> e(((" ")))
```

### SD-16 Two people create draft orders at once

Why there are no duplicate orders. Work Orders are created the same way, one per lot. Details in [ARCHITECTURE.md, section 6](ARCHITECTURE.md#6-no-duplicate-orders).

<!-- so-do: SD-16_trinh_tu_tao_don -->
```mermaid
sequenceDiagram
  actor B1 as Người mua 1
  actor B2 as Người mua 2
  participant O as services/orders.py
  participant DB as MariaDB
  participant E as Đơn mua hàng (ERPNext)
  B1->>O: Tạo Đơn mua hàng nháp
  O->>DB: đọc kế hoạch và các dòng, có khóa
  Note over O,DB: từ chối khi kế hoạch chưa duyệt hoặc đã đóng
  DB-->>O: đã khóa cho người mua 1
  B2->>O: Tạo Đơn mua hàng nháp
  O->>DB: đọc kế hoạch, có khóa
  Note over B2,DB: chờ đến khi người mua 1 xong
  loop mỗi nhóm nhà cung cấp và ngày đặt chưa có đơn
    O->>E: tạo bản nháp, giá và ngày của kế hoạch
    E-->>O: số đơn
    O->>DB: ghi số đơn vào các đợt giao
  end
  O->>DB: commit, mở khóa
  O-->>B1: Đã tạo n đơn nháp
  DB-->>O: dòng mới nhất, đã có số đơn
  O-->>B2: Đã tạo 0 đơn nháp
```

## 4. ERPNext data used by the app

The data model of `LED Plan` and its child tables is in [ARCHITECTURE.md, section 3](ARCHITECTURE.md#3-data-model). The two diagrams below are the part of
ERPNext that the app reads or creates; only the fields it uses are shown.

### SD-26 Masters

<!-- so-do: SD-26_erd_danh_muc -->
```mermaid
erDiagram
  ITEM ||--o{ BOM : "được làm theo"
  BOM ||--|{ BOM_ITEM : "gồm"
  BOM ||--o{ BOM_OPERATION : "qua công đoạn"
  BOM_ITEM }o--|| ITEM : "vật tư hoặc bán thành phẩm"
  BOM_ITEM }o--o| BOM : "định mức của bán thành phẩm"
  BOM_OPERATION }o--|| WORKSTATION : "làm trên"
  WORKSTATION }o--|| WORKSTATION_TYPE : "thuộc loại"
  WORKSTATION }o--o| HOLIDAY_LIST : "nghỉ theo"
  COMPANY }o--|| HOLIDAY_LIST : "lịch mặc định"
  HOLIDAY_LIST ||--|{ HOLIDAY : "ngày nghỉ"
  ITEM ||--o{ ITEM_PRICE : "có giá"
  SUPPLIER ||--o{ ITEM_PRICE : "báo giá"
  SUPPLIER ||--o{ PRICING_RULE : "cho bậc giá"
  PRICING_RULE }o--|{ ITEM : "áp dụng cho"
  ITEM {
    string item_code PK
    string stock_uom
    float safety_stock "tồn an toàn vật tư"
    float min_order_qty "lượng đặt tối thiểu"
  }
  BOM {
    string name PK
    string item FK
    float quantity
    check is_default
  }
  BOM_ITEM {
    string item_code FK
    float stock_qty "lượng cho một mẻ"
    string bom_no FK
  }
  BOM_OPERATION {
    string operation
    string workstation FK
    float time_in_mins
    currency hour_rate
  }
  WORKSTATION {
    string name PK
    string workstation_type FK "máy cùng loại thay được nhau"
    float total_working_hours
    int production_capacity
    currency hour_rate
  }
  SUPPLIER {
    string name PK
    percent on_time_rate "trường app thêm vào"
    check disabled
    check on_hold
  }
  ITEM_PRICE {
    string item_code FK
    string supplier FK "trống là giá chuẩn"
    currency price_list_rate
    int lead_time_days
    int packing_unit
    date valid_from
    date valid_upto
  }
  PRICING_RULE {
    float min_qty "ngưỡng của bậc"
    percent discount_percentage
    string supplier FK
  }
  HOLIDAY {
    date holiday_date
    check weekly_off
  }
```

### SD-27 Documents

<!-- so-do: SD-27_erd_chung_tu -->
```mermaid
erDiagram
  SALES_ORDER ||--|{ SALES_ORDER_ITEM : "gồm"
  LED_PLAN ||--o{ LED_PLAN_MATERIAL : "đợt giao"
  LED_PLAN ||--|{ LED_PLAN_LOT : "lô"
  LED_PLAN_MATERIAL }o--o| PURCHASE_ORDER : "gom vào"
  PURCHASE_ORDER ||--|{ PURCHASE_ORDER_ITEM : "gồm"
  PURCHASE_ORDER_ITEM ||--o{ PURCHASE_RECEIPT_ITEM : "được nhận bởi"
  PURCHASE_RECEIPT ||--|{ PURCHASE_RECEIPT_ITEM : "gồm"
  LED_PLAN_LOT |o--o| WORK_ORDER : "một lệnh"
  WORK_ORDER ||--|{ JOB_CARD : "mỗi công đoạn"
  WORK_ORDER ||--o{ STOCK_ENTRY : "nhập kho"
  STOCK_ENTRY ||--|{ STOCK_ENTRY_DETAIL : "vật tư, thành phẩm"
  STOCK_ENTRY ||--o{ ADDITIONAL_COST : "chi phí"
  PURCHASE_RECEIPT_ITEM ||--o{ STOCK_LEDGER_ENTRY : "tăng tồn"
  STOCK_ENTRY_DETAIL ||--|{ STOCK_LEDGER_ENTRY : "tăng, giảm tồn"
  SALES_ORDER_ITEM {
    string item_code FK
    float stock_qty
    date delivery_date "ngày của nhu cầu"
  }
  LED_PLAN_MATERIAL {
    string item_code FK
    date required_by
    float order_qty
    string purchase_order FK
    string purchase_order_item FK
  }
  LED_PLAN_LOT {
    string lot
    float qty
    date sale_date
    date expected_finish
    string work_order FK
  }
  PURCHASE_ORDER {
    string name PK
    string supplier FK
    date transaction_date "ngày đặt của kế hoạch"
    string status
  }
  PURCHASE_ORDER_ITEM {
    float qty
    currency rate
    date schedule_date "ngày hẹn giao"
    float received_qty
  }
  PURCHASE_RECEIPT {
    string name PK
    date posting_date "ngày giao thật"
  }
  PURCHASE_RECEIPT_ITEM {
    float qty
    currency rate
    string purchase_order_item FK
  }
  WORK_ORDER {
    string name PK
    string bom_no FK
    float qty
    float produced_qty
    float process_loss_qty "số hỏng"
    date planned_end_date
    currency additional_operating_cost "tăng ca"
    string status
  }
  JOB_CARD {
    string name PK
    string work_order FK
    string operation
    string workstation FK
    float total_completed_qty
    float total_time_in_mins
  }
  STOCK_ENTRY {
    string name PK
    string purpose "Manufacture"
    string work_order FK
    float process_loss_qty
  }
  STOCK_ENTRY_DETAIL {
    string item_code FK
    string s_warehouse "kho trừ"
    string t_warehouse "kho nhập"
    float transfer_qty
    currency basic_amount
  }
  ADDITIONAL_COST {
    currency amount
    check has_operating_cost "công đoạn hay chi phí thêm"
  }
```

`ADDITIONAL_COST` is the ERPNext table *Landed Cost Taxes and Charges*, shown on the **Additional Costs** tab of a Stock Entry.

## 5. Product structure and routing

The multi-level BOM of *LED Downlight 9W* in the demo data. Numbers in brackets are quantities per lamp; operations show their minutes.
The LED module and the driver are made in parallel and final assembly waits for both: 59 minutes of work per lamp in total.

<!-- so-do: SD-30_cay_san_pham -->
```mermaid
flowchart BT
  fg["<b>LED Downlight 9W</b><br/>lắp ráp cuối 19 phút → kiểm tra điện 14 phút → đóng gói 6 phút"]
  md["<b>Module LED</b> (1)<br/>lắp module 10 phút"]
  dr["<b>Bộ nguồn</b> (1)<br/>lắp bộ nguồn 10 phút"]
  md & dr --> fg
  h["Vỏ nhôm (1)"] & k["Tản nhiệt nhôm (1)"] & t["Tấm tán quang (1)"] & w1["Dây silicone (1)"] & b["Hộp giấy (1)"] --> fg
  p["Mạch nhôm LED (1)"] & c["Chip LED 3030 (6)"] & g["Keo tản nhiệt (1)"] --> md
  dp["Mạch nguồn (1)"] & ic["IC nguồn AC DC (1)"] & cn["Đầu nối (2)"] & w2["Dây silicone (1)"] --> dr
```
