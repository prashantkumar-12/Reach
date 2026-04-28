import pandas as pd
import sqlite3

# Connect to the database
conn = sqlite3.connect('output/db/retail_dw.db')

print("=== TABLES IN DATABASE ===")
print(pd.read_sql_query("SELECT name FROM sqlite_master WHERE type='table';", conn))

print("\n=== FIRST 10 ROWS FROM FACT TABLE ===")
print(pd.read_sql_query("SELECT * FROM fact_order_items LIMIT 10;", conn))

print("\n=== SALES BY CITY ===")
print(pd.read_sql_query("""
    SELECT 
        c.city,
        COUNT(*) as total_orders,
        ROUND(SUM(f.item_total), 2) as total_sales
    FROM fact_order_items f
    JOIN dim_customer c ON f.customer_key = c.customer_key
    GROUP BY c.city;
""", conn))

print("\n=== SALES BY PRODUCT CATEGORY ===")
print(pd.read_sql_query("""
    SELECT 
        p.category_name,
        ROUND(SUM(f.item_total), 2) as total_sales,
        COUNT(*) as items_sold
    FROM fact_order_items f
    JOIN dim_product p ON f.product_key = p.product_key
    GROUP BY p.category_name;
""", conn))

print("\n=== ORDERS BY DELIVERY METHOD ===")
print(pd.read_sql_query("""
    SELECT 
        d.method_name,
        COUNT(*) as total_orders
    FROM fact_order_items f
    JOIN dim_delivery_method d ON f.delivery_method_key = d.delivery_method_key
    GROUP BY d.method_name;
""", conn))

conn.close()