-- ============================================================================
-- Fashion E-Commerce Sales, Discount & Return Rate (RTO) Analytical Queries
-- Demonstrates: CTEs, Window Functions (DENSE_RANK, LAG, SUM OVER), CASE Logic
-- ============================================================================

-- Q1: Executive KPI Summary
WITH base_metrics AS (
    SELECT
        COUNT(*) AS total_orders,
        SUM(CASE WHEN order_status <> 'Cancelled' THEN 1 ELSE 0 END) AS shipped_orders,
        SUM(CASE WHEN order_status = 'Delivered' THEN 1 ELSE 0 END) AS delivered_orders,
        SUM(CASE WHEN order_status = 'Returned' THEN 1 ELSE 0 END) AS returned_orders,
        SUM(CASE WHEN order_status = 'RTO' THEN 1 ELSE 0 END) AS rto_orders,
        SUM(CASE WHEN order_status <> 'Cancelled' THEN selling_price ELSE 0 END) AS gross_gmv,
        SUM(net_revenue) AS net_realized_revenue,
        SUM(reverse_logistics_cost) AS total_reverse_logistics_loss,
        SUM(net_margin) AS total_net_margin
    FROM orders
)
SELECT
    total_orders,
    shipped_orders,
    delivered_orders,
    returned_orders,
    rto_orders,
    ROUND(gross_gmv, 2) AS gross_gmv,
    ROUND(net_realized_revenue, 2) AS net_realized_revenue,
    ROUND(gross_gmv - net_realized_revenue, 2) AS return_and_rto_gmv_leakage,
    ROUND(gross_gmv * 1.0 / NULLIF(shipped_orders, 0), 2) AS avg_order_value,
    ROUND(returned_orders * 100.0 / NULLIF(delivered_orders + returned_orders, 0), 2) AS customer_return_rate_pct,
    ROUND(rto_orders * 100.0 / NULLIF(shipped_orders, 0), 2) AS rto_rate_pct,
    ROUND(total_reverse_logistics_loss, 2) AS total_reverse_logistics_loss,
    ROUND(total_net_margin, 2) AS total_net_margin,
    ROUND(total_net_margin * 100.0 / NULLIF(net_realized_revenue, 0), 2) AS net_margin_pct
FROM base_metrics;


-- Q2: Category Performance, Return Rate & Margin Impact (Window Ranking)
WITH category_agg AS (
    SELECT
        p.category,
        COUNT(*) AS shipped_orders,
        SUM(CASE WHEN o.order_status = 'Delivered' THEN 1 ELSE 0 END) AS delivered_orders,
        SUM(CASE WHEN o.order_status = 'Returned' THEN 1 ELSE 0 END) AS returned_orders,
        SUM(CASE WHEN o.order_status = 'RTO' THEN 1 ELSE 0 END) AS rto_orders,
        ROUND(SUM(o.selling_price), 2) AS gross_gmv,
        ROUND(SUM(o.net_revenue), 2) AS net_revenue,
        ROUND(SUM(o.reverse_logistics_cost), 2) AS reverse_logistics_cost,
        ROUND(SUM(o.net_margin), 2) AS net_margin
    FROM orders o
    JOIN products p ON o.product_id = p.product_id
    WHERE o.order_status <> 'Cancelled'
    GROUP BY p.category
)
SELECT
    category,
    shipped_orders,
    ROUND(returned_orders * 100.0 / NULLIF(delivered_orders + returned_orders, 0), 2) AS return_rate_pct,
    ROUND(rto_orders * 100.0 / NULLIF(shipped_orders, 0), 2) AS rto_rate_pct,
    gross_gmv,
    net_revenue,
    reverse_logistics_cost,
    net_margin,
    ROUND(net_revenue * 100.0 / SUM(net_revenue) OVER (), 2) AS revenue_share_pct,
    DENSE_RANK() OVER (ORDER BY (returned_orders * 1.0 / NULLIF(delivered_orders + returned_orders, 0)) DESC) AS return_risk_rank
FROM category_agg
ORDER BY return_risk_rank;


-- Q3: Discount Band Elasticity & Return Cannibalization
WITH discount_bands AS (
    SELECT
        CASE
            WHEN discount_pct <= 10 THEN '01. Low (0-10%)'
            WHEN discount_pct <= 25 THEN '02. Moderate (11-25%)'
            WHEN discount_pct <= 40 THEN '03. High (26-40%)'
            ELSE '04. Deep (>40%)'
        END AS discount_band,
        order_status,
        selling_price,
        net_revenue,
        net_margin
    FROM orders
    WHERE order_status <> 'Cancelled'
)
SELECT
    discount_band,
    COUNT(*) AS shipped_orders,
    ROUND(AVG(selling_price), 2) AS avg_selling_price,
    ROUND(SUM(CASE WHEN order_status = 'Returned' THEN 1 ELSE 0 END) * 100.0 /
          NULLIF(SUM(CASE WHEN order_status IN ('Delivered', 'Returned') THEN 1 ELSE 0 END), 0), 2) AS return_rate_pct,
    ROUND(SUM(net_revenue), 2) AS net_revenue,
    ROUND(SUM(net_margin), 2) AS net_margin,
    ROUND(SUM(net_margin) * 100.0 / NULLIF(SUM(net_revenue), 0), 2) AS net_margin_pct
FROM discount_bands
GROUP BY discount_band
ORDER BY discount_band;


-- Q4: Payment Mode x City Tier RTO Matrix
SELECT
    c.city_tier,
    CASE WHEN o.payment_mode = 'COD' THEN 'COD' ELSE 'Prepaid (UPI/Card/Wallet)' END AS payment_channel,
    COUNT(*) AS shipped_orders,
    SUM(CASE WHEN o.order_status = 'RTO' THEN 1 ELSE 0 END) AS rto_orders,
    ROUND(SUM(CASE WHEN o.order_status = 'RTO' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS rto_rate_pct,
    ROUND(SUM(CASE WHEN o.order_status = 'RTO' THEN o.reverse_logistics_cost ELSE 0 END), 2) AS rto_logistics_loss
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
WHERE o.order_status <> 'Cancelled'
GROUP BY c.city_tier, payment_channel
ORDER BY c.city_tier, rto_rate_pct DESC;


-- Q5: Return & RTO Root-Cause Breakdown
SELECT
    return_reason,
    COUNT(*) AS incident_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS share_of_failed_orders_pct,
    ROUND(SUM(selling_price), 2) AS gmv_lost,
    ROUND(SUM(reverse_logistics_cost), 2) AS reverse_logistics_cost
FROM orders
WHERE order_status IN ('Returned', 'RTO')
GROUP BY return_reason
ORDER BY incident_count DESC;


-- Q6: Monthly Net Revenue, Return Rate & MoM Growth (LAG Window Function)
WITH monthly AS (
    SELECT
        STRFTIME('%Y-%m', order_date) AS order_month,
        COUNT(*) AS shipped_orders,
        ROUND(SUM(selling_price), 2) AS gross_gmv,
        ROUND(SUM(net_revenue), 2) AS net_revenue,
        ROUND(SUM(CASE WHEN order_status = 'Returned' THEN 1 ELSE 0 END) * 100.0 /
              NULLIF(SUM(CASE WHEN order_status IN ('Delivered', 'Returned') THEN 1 ELSE 0 END), 0), 2) AS return_rate_pct
    FROM orders
    WHERE order_status <> 'Cancelled'
    GROUP BY order_month
)
SELECT
    order_month,
    shipped_orders,
    gross_gmv,
    net_revenue,
    return_rate_pct,
    ROUND(
        (net_revenue - LAG(net_revenue) OVER (ORDER BY order_month)) * 100.0 /
        NULLIF(LAG(net_revenue) OVER (ORDER BY order_month), 0),
        2
    ) AS mom_net_revenue_growth_pct
FROM monthly
ORDER BY order_month;


-- Q7: Top 10 Return-Heavy Brands Requiring Size-Guide / QC Intervention
WITH brand_stats AS (
    SELECT
        p.brand,
        p.category,
        COUNT(*) AS shipped_orders,
        SUM(CASE WHEN o.order_status = 'Delivered' THEN 1 ELSE 0 END) AS delivered_orders,
        SUM(CASE WHEN o.order_status = 'Returned' THEN 1 ELSE 0 END) AS returned_orders,
        SUM(CASE WHEN o.return_reason = 'Size/Fit Issue' THEN 1 ELSE 0 END) AS size_fit_returns,
        ROUND(SUM(o.reverse_logistics_cost), 2) AS reverse_logistics_cost
    FROM orders o
    JOIN products p ON o.product_id = p.product_id
    WHERE o.order_status <> 'Cancelled'
    GROUP BY p.brand, p.category
    HAVING COUNT(*) >= 100
)
SELECT
    brand,
    category,
    shipped_orders,
    returned_orders,
    ROUND(returned_orders * 100.0 / NULLIF(delivered_orders + returned_orders, 0), 2) AS return_rate_pct,
    ROUND(size_fit_returns * 100.0 / NULLIF(returned_orders, 0), 2) AS size_fit_share_pct,
    reverse_logistics_cost,
    RANK() OVER (ORDER BY (returned_orders * 1.0 / NULLIF(delivered_orders + returned_orders, 0)) DESC) AS priority_rank
FROM brand_stats
ORDER BY priority_rank
LIMIT 10;
