import pandas as pd
from sqlalchemy import create_engine

# 1. Database Connection
# Replace 'root' with your actual PostgreSQL password if it's different
engine = create_engine('postgresql://postgres:root@localhost:5432/olist_ecommerce')

# 2. SQL Query (RFM Extraction)
query = """
SELECT 
    c.customer_unique_id,
    COUNT(DISTINCT o.order_id) AS frequency,
    SUM(p.payment_value) AS monetary,
    ('2018-09-03'::timestamp - MAX(o.order_purchase_timestamp)) AS recency
FROM customers c
JOIN orders o ON c.customer_id = o.customer_id
JOIN order_payments p ON o.order_id = p.order_id
WHERE o.order_status = 'delivered'
GROUP BY c.customer_unique_id;
"""

print("Connecting to PostgreSQL...")
df = pd.read_sql(query, engine)
print(f"Loaded {len(df)} records.")

# 3. Data Cleaning
# Convert the Postgres 'timedelta' into a simple integer for days
df['recency_days'] = df['recency'].apply(lambda x: x.days)

# 4. Defining Churn (1 = Gone, 0 = Active)
# We define churned as anyone who hasn't shopped in over 180 days
df['is_churned'] = df['recency_days'].apply(lambda x: 1 if x > 180 else 0)

# 5. Tier Analysis (Segmentation Logic)
def get_tier(monetary):
    if monetary > 500: return 'Gold'
    elif monetary > 100: return 'Silver'
    else: return 'Bronze'

df['tier'] = df['monetary'].apply(get_tier)

# 6. RULE-BASED RISK SCORING (The "No-ML" Brain)
def calculate_risk_score(row):
    # If they are already past the 180-day mark, they are 100% churned
    if row['is_churned'] == 1:
        return 1.0
    
    # Logic: High-Value (Gold) customers who are approaching the 180-day limit
    if row['tier'] == 'Gold' and row['recency_days'] > 120:
        return 0.90 # 90% Risk
    
    # Logic: Silver customers who haven't shopped in over 140 days
    elif row['tier'] == 'Silver' and row['recency_days'] > 140:
        return 0.70 # 70% Risk
    
    # Logic: Anyone nearing the churn deadline
    elif row['recency_days'] > 160:
        return 0.80 # 80% Risk
    
    # Otherwise, they are low risk
    else:
        return 0.20 # 20% Risk

# Create the score column
df['churn_prediction_score'] = df.apply(calculate_risk_score, axis=1)

# 7. Final Cleanup for Power BI
powerbi_ready_df = df[[
    'customer_unique_id', 
    'frequency', 
    'monetary', 
    'recency_days', 
    'tier', 
    'is_churned', 
    'churn_prediction_score'
]].copy()

# 8. Save the CSV
powerbi_ready_df.to_csv('olist_for_powerbi_no_ml.csv', index=False)

print("✅ SUCCESS: 'olist_for_powerbi_no_ml.csv' is ready!")