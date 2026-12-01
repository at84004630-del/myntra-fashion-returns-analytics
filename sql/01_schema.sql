-- Relational Schema for Fashion E-Commerce Returns & Margin Analytics
-- Compatible with SQLite and PostgreSQL

DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS customers;

CREATE TABLE customers (
    customer_id VARCHAR(20) PRIMARY KEY,
    city_tier VARCHAR(10) NOT NULL,
    is_insider_member INTEGER NOT NULL,
    signup_date DATE NOT NULL
);

CREATE TABLE products (
    product_id VARCHAR(20) PRIMARY KEY,
    category VARCHAR(50) NOT NULL,
    brand VARCHAR(50) NOT NULL,
    mrp NUMERIC(10, 2) NOT NULL,
    unit_cogs NUMERIC(10, 2) NOT NULL
);

CREATE TABLE orders (
    order_id VARCHAR(20) PRIMARY KEY,
    order_date DATE NOT NULL,
    customer_id VARCHAR(20) NOT NULL REFERENCES customers(customer_id),
    product_id VARCHAR(20) NOT NULL REFERENCES products(product_id),
    size VARCHAR(15) NOT NULL,
    quantity INTEGER NOT NULL,
    mrp_total NUMERIC(10, 2) NOT NULL,
    discount_pct INTEGER NOT NULL,
    selling_price NUMERIC(10, 2) NOT NULL,
    cogs_total NUMERIC(10, 2) NOT NULL,
    forward_shipping_cost NUMERIC(10, 2) NOT NULL,
    reverse_logistics_cost NUMERIC(10, 2) NOT NULL,
    payment_mode VARCHAR(20) NOT NULL,
    order_status VARCHAR(20) NOT NULL,
    return_reason VARCHAR(50) NOT NULL,
    net_revenue NUMERIC(10, 2) NOT NULL,
    net_margin NUMERIC(10, 2) NOT NULL
);

CREATE INDEX idx_orders_date ON orders(order_date);
CREATE INDEX idx_orders_customer ON orders(customer_id);
CREATE INDEX idx_orders_product ON orders(product_id);
CREATE INDEX idx_orders_status ON orders(order_status);
