# Power BI Data Model & DAX Measures — Fashion Returns & RTO Analytics

## Star Schema Data Model

- **Fact Table:** `orders` (`order_id`, `order_date`, `customer_id`, `product_id`, `discount_pct`, `selling_price`, `cogs_total`, `forward_shipping_cost`, `reverse_logistics_cost`, `payment_mode`, `order_status`, `return_reason`, `net_revenue`, `net_margin`)
- **Dimension Tables:**
  - `products` (`product_id` [1:*], `category`, `brand`, `mrp`, `unit_cogs`)
  - `customers` (`customer_id` [1:*], `city_tier`, `is_insider_member`, `signup_date`)
  - `Calendar` (generated via `CALENDARAUTO()`, `Date` [1:*] `orders[order_date]`)

---

## Core KPI Measures (DAX)

```dax
Total Shipped Orders =
CALCULATE(
    COUNTROWS(orders),
    orders[order_status] <> "Cancelled"
)

Gross GMV =
CALCULATE(
    SUM(orders[selling_price]),
    orders[order_status] <> "Cancelled"
)

Net Realized Revenue =
SUM(orders[net_revenue])

GMV Leakage (Returns + RTO) =
[Gross GMV] - [Net Realized Revenue]

Average Order Value (AOV) =
DIVIDE([Gross GMV], [Total Shipped Orders], 0)

Customer Return Rate % =
VAR ReturnedOrders = CALCULATE(COUNTROWS(orders), orders[order_status] = "Returned")
VAR DeliveredOrReturned = CALCULATE(COUNTROWS(orders), orders[order_status] IN {"Delivered", "Returned"})
RETURN
DIVIDE(ReturnedOrders, DeliveredOrReturned, 0)

COD RTO Rate % =
VAR CodRTO = CALCULATE(COUNTROWS(orders), orders[payment_mode] = "COD", orders[order_status] = "RTO")
VAR CodShipped = CALCULATE(COUNTROWS(orders), orders[payment_mode] = "COD", orders[order_status] <> "Cancelled")
RETURN
DIVIDE(CodRTO, CodShipped, 0)

Reverse Logistics Loss =
SUM(orders[reverse_logistics_cost])

Net Contribution Margin =
SUM(orders[net_margin])

Net Margin % =
DIVIDE([Net Contribution Margin], [Net Realized Revenue], 0)

MoM Net Revenue Growth % =
VAR PrevMonthRev =
    CALCULATE(
        [Net Realized Revenue],
        DATEADD('Calendar'[Date], -1, MONTH)
    )
RETURN
DIVIDE([Net Realized Revenue] - PrevMonthRev, PrevMonthRev, BLANK())
```
