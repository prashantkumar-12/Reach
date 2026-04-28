import pandas as pd
import json
import sqlite3
from pathlib import Path

# load all the source files first
print("Loading source data...")

customers = pd.read_csv('source_data/customers.csv')
products = pd.read_csv('source_data/products.csv')
categories = pd.read_csv('source_data/categories.csv')
delivery_methods = pd.read_csv('source_data/delivery_methods.csv')

# orders come as a nested JSON from the POS system not a flat file
# so need to handle this differently from the CSVs
with open('source_data/orders.json', 'r') as f:
    orders_raw = json.load(f)


# the tricky bit orders.json has items nested inside each order
# need to split this into two separate lists before i can work with them
# order headers (one row per order) and items (one row per item)
order_headers = []
order_items = []

for order in orders_raw:
    order_headers.append({
        'order_id': order['order_id'],
        'customer_id': order['customer_id'],
        'delivery_method_id': order['delivery_method_id'],
        'order_date': order['order_date'],
        'source_system': order['metadata']['source']  # keeping this for traceability
    })

    # now looped through the nested items for this order
    # each item becomes its own row this is the grain of our fact table
    for item in order['items']:
        order_items.append({
            'order_id': order['order_id'],
            'item_id': item['item_id'],
            'product_id': item['product_id'],
            'product_name': item.get('product_name'),  # not always in the JSON so using .get()
            'quantity': item['quantity'],
            'special_instructions': item.get('special_instructions')  # optional field, only on some rows
        })

orders_df = pd.DataFrame(order_headers)
items_df = pd.DataFrame(order_items)

print(f"Loaded {len(orders_df)} orders and {len(items_df)} order items")


# now building the star schema tables

# dim_customer - keeping this as SCD Type 1 (simple overwrite)
# no requirement to track historical changes for this exercise
# in production i'd look at Type 2 if we needed to track address changes etc
dim_customer = customers.copy()
dim_customer.rename(columns={'id': 'customer_key'}, inplace=True)

# dim_product joined category in here rather than keeping it separate
# means analysts don't need an extra join just to filter or group by category
# slight redundancy but much cleaner for BI queries
dim_product = products.merge(categories, left_on='category_id', right_on='id', how='left')
dim_product.rename(columns={'id_x': 'product_key', 'id_y': 'category_key'}, inplace=True)
dim_product = dim_product[['product_key', 'product_name', 'manufacturer', 'price', 'category_key', 'category_name']]

# dim_delivery_method - straightforward, just rename the key column
dim_delivery_method = delivery_methods.copy()
dim_delivery_method.rename(columns={'id': 'delivery_method_key'}, inplace=True)

# fact_order_items grain is one row per item in an order
# chaining the merges to pull in all the foreign keys from each dimension
# using left joins so nothing gets silently dropped if there's a missing reference
fact_order_items = items_df.merge(orders_df, on='order_id', how='left') \
                           .merge(dim_customer, left_on='customer_id', right_on='customer_key', how='left') \
                           .merge(dim_product, left_on='product_id', right_on='product_key', how='left') \
                           .merge(dim_delivery_method, left_on='delivery_method_id', right_on='delivery_method_key', how='left')

# pre calculating item_total so BI tools dont have to do it every query
fact_order_items['item_total'] = fact_order_items['quantity'] * fact_order_items['price']

# trimming down to just the columns we actually need in the fact table
fact_columns = [
    'order_id', 'item_id', 'customer_key', 'product_key', 'delivery_method_key',
    'order_date', 'quantity', 'price', 'item_total', 'special_instructions'
]
fact_order_items = fact_order_items[fact_columns]

print("Star schema tables ready!")


# writing everything out to SQLite easiest way to demo live queries for my interview
# also saving CSVs as a backup
db_path = Path('output/db/retail_dw.db')
db_path.parent.mkdir(parents=True, exist_ok=True)

conn = sqlite3.connect(db_path)

dim_customer.to_sql('dim_customer', conn, if_exists='replace', index=False)
dim_product.to_sql('dim_product', conn, if_exists='replace', index=False)
dim_delivery_method.to_sql('dim_delivery_method', conn, if_exists='replace', index=False)
fact_order_items.to_sql('fact_order_items', conn, if_exists='replace', index=False)

output_dir = Path('output')
dim_customer.to_csv(output_dir / 'dim_customer.csv', index=False)
dim_product.to_csv(output_dir / 'dim_product.csv', index=False)
dim_delivery_method.to_csv(output_dir / 'dim_delivery_method.csv', index=False)
fact_order_items.to_csv(output_dir / 'fact_order_items.csv', index=False)

print(f"All tables written to SQLite: {db_path}")
print("CSVs also saved in output/ folder")
conn.close()