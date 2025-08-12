import streamlit as st
import pandas as pd
import sqlalchemy
import matplotlib.pyplot as plt
import os
from sqlalchemy import text

# --- DB Connection and Table Creation ---
engine = sqlalchemy.create_engine('sqlite:///food_waste.db')

# Define table_exists first
def table_exists(table_name):
    query = text(f"SELECT name FROM sqlite_master WHERE type='table' AND name='{table_name}';")
    with engine.connect() as conn:
        result = conn.execute(query).fetchone()
    return result is not None

# Then define create_tables_if_missing after table_exists
# IMPORTANT: Adjust this path to where your CSV files are located
# A relative path might be more portable, e.g., './data' if a 'data' folder
# is in the same directory as your script.
CSV_FOLDER = r"C:\Users\chand\local_food_wastage\data" 

def create_tables_if_missing():
    tables_needed = {
        "providers": "providers_data.csv",
        "receivers": "receivers_data.csv",
        "food_listings": "food_listings_data.csv",
        "claims": "claims_data.csv"
    }
    for table, csv_file in tables_needed.items():
        if not table_exists(table):
            csv_path = os.path.join(CSV_FOLDER, csv_file)
            if os.path.exists(csv_path):
                df = pd.read_csv(csv_path)
                df.to_sql(table, engine, if_exists='replace', index=False)
                st.success(f"Table '{table}' created from {csv_file}")
            else:
                st.error(f"CSV file for table '{table}' not found at {csv_path}")

# Now call it to ensure tables exist
create_tables_if_missing()

# --- Streamlit App ---
st.title("Local Food Wastage Management System - SQL Queries Dashboard")

# --- Filters in Sidebar ---
with st.sidebar:
    st.header("Filters")
    
    cities = []
    cities_food = []
    provider_types = []
    food_types = []
    meal_types = []

    if table_exists("providers"):
        cities = pd.read_sql("SELECT DISTINCT City FROM providers WHERE City IS NOT NULL", engine)['City'].tolist()
        provider_types = pd.read_sql("SELECT DISTINCT Type FROM providers WHERE Type IS NOT NULL", engine)['Type'].tolist()

    if table_exists("food_listings"):
        cities_food = pd.read_sql("SELECT DISTINCT Location FROM food_listings WHERE Location IS NOT NULL", engine)['Location'].tolist()
        food_types = pd.read_sql("SELECT DISTINCT Food_Type FROM food_listings WHERE Food_Type IS NOT NULL", engine)['Food_Type'].tolist()
        meal_types = pd.read_sql("SELECT DISTINCT Meal_Type FROM food_listings WHERE Meal_Type IS NOT NULL", engine)['Meal_Type'].tolist()

    selected_city = st.selectbox("Select Provider City", options=["All"] + sorted(cities))
    selected_location = st.selectbox("Select Food Location", options=["All"] + sorted(cities_food))
    selected_provider_type = st.selectbox("Select Provider Type", options=["All"] + sorted(provider_types))
    selected_food_type = st.selectbox("Select Food Type", options=["All"] + sorted(food_types))
    selected_meal_type = st.selectbox("Select Meal Type", options=["All"] + sorted(meal_types))

# Helper function to apply filters dynamically
# This is a more robust version that checks for the presence of aliases
def apply_filters_to_query(query, selected_city, selected_location, selected_provider_type, selected_food_type, selected_meal_type):
    conditions = []
    
    # Check if 'providers' table (or alias 'p') is in the query
    if selected_city != "All" and ('providers' in query or 'p.' in query):
        conditions.append(f"p.City = '{selected_city}'")
    
    if selected_provider_type != "All" and ('providers' in query or 'p.' in query):
        conditions.append(f"p.Type = '{selected_provider_type}'")

    # Check if 'food_listings' table (or alias 'f') is in the query
    if selected_location != "All" and ('food_listings' in query or 'f.' in query):
        conditions.append(f"f.Location = '{selected_location}'")
        
    if selected_food_type != "All" and ('food_listings' in query or 'f.' in query):
        conditions.append(f"f.Food_Type = '{selected_food_type}'")

    if selected_meal_type != "All" and ('food_listings' in query or 'f.' in query):
        conditions.append(f"f.Meal_Type = '{selected_meal_type}'")

    if conditions:
        if 'WHERE' in query.upper():
            query += " AND " + " AND ".join(conditions)
        else:
            query += " WHERE " + " AND ".join(conditions)
            
    return query

st.markdown("---")

# --- All 15 Queries with Filter Logic Applied ---

# 1. Number of food providers and receivers by city
st.subheader("1. Number of Food Providers and Receivers by City")
if table_exists("providers") and table_exists("receivers"):
    q1_providers = "SELECT City, COUNT(*) AS Provider_Count FROM providers"
    if selected_city != "All":
        q1_providers += f" WHERE City = '{selected_city}'"
    q1_providers += " GROUP BY City"
    
    q1_receivers = "SELECT City, COUNT(*) AS Receiver_Count FROM receivers"
    if selected_city != "All": # Assuming a receiver is in the same city as the provider
        q1_receivers += f" WHERE City = '{selected_city}'"
    q1_receivers += " GROUP BY City"
    
    df_providers = pd.read_sql(q1_providers, engine)
    df_receivers = pd.read_sql(q1_receivers, engine)
    st.write("Providers per City:")
    st.dataframe(df_providers)
    st.write("Receivers per City:")
    st.dataframe(df_receivers)
else:
    st.warning("Tables 'providers' or 'receivers' missing.")

# 2. Which type of food provider contributes the most food?
st.subheader("2. Food Provider Types Contribution")
if table_exists("providers") and table_exists("food_listings"):
    q2 = """
    SELECT p.Type, COUNT(f.Food_ID) AS Contributions
    FROM providers p
    JOIN food_listings f ON p.Provider_ID = f.Provider_ID
    """
    q2_filtered = apply_filters_to_query(q2, selected_city, selected_location, selected_provider_type, selected_food_type, selected_meal_type)
    q2_final = q2_filtered + " GROUP BY p.Type ORDER BY Contributions DESC"
    df2 = pd.read_sql(q2_final, engine)
    st.dataframe(df2)
else:
    st.warning("Tables 'providers' or 'food_listings' missing.")

# 3. Contact info of food providers in a specific city
st.subheader(f"3. Contact Info of Providers in City: {selected_city if selected_city != 'All' else 'All Cities'}")
if table_exists("providers"):
    q3 = "SELECT Name, Contact, City FROM providers"
    if selected_city != "All":
        q3 += f" WHERE City = '{selected_city}'"
    df3 = pd.read_sql(q3, engine)
    st.dataframe(df3)
else:
    st.warning("Table 'providers' missing.")

# 4. Receivers who have claimed the most food
st.subheader("4. Receivers Who Have Claimed the Most Food")
if table_exists("receivers") and table_exists("claims"):
    q4 = """
    SELECT r.Name, r.City, COUNT(c.Claim_ID) AS Number_Of_Claims
    FROM receivers r
    JOIN claims c ON r.Receiver_ID = c.Receiver_ID
    """
    if selected_city != "All": 
        q4 += f" WHERE r.City = '{selected_city}'"
    q4 += " GROUP BY r.Name, r.City ORDER BY Number_Of_Claims DESC LIMIT 10"
    df4 = pd.read_sql(q4, engine)
    st.dataframe(df4)
else:
    st.warning("Tables 'receivers' or 'claims' missing.")

# 5. Total quantity of food available from all providers
st.subheader("5. Total Quantity of Food Available")
if table_exists("food_listings"):
    q5 = "SELECT SUM(Quantity) AS Total_Food_Quantity FROM food_listings"
    conditions = []
    if selected_location != "All":
        conditions.append(f"Location = '{selected_location}'")
    if selected_food_type != "All":
        conditions.append(f"Food_Type = '{selected_food_type}'")
    if selected_meal_type != "All":
        conditions.append(f"Meal_Type = '{selected_meal_type}'")
    
    if conditions:
        q5 += " WHERE " + " AND ".join(conditions)

    df5 = pd.read_sql(q5, engine)
    st.write(f"Total food quantity available: {df5['Total_Food_Quantity'][0]}")
else:
    st.warning("Table 'food_listings' missing.")

# 6. City with highest number of food listings
st.subheader("6. City with Highest Number of Food Listings")
if table_exists("food_listings"):
    q6 = "SELECT Location, COUNT(*) AS Listings FROM food_listings"
    if selected_location != "All":
         q6 += f" WHERE Location = '{selected_location}'"
    q6 += " GROUP BY Location ORDER BY Listings DESC LIMIT 1"
    df6 = pd.read_sql(q6, engine)
    st.dataframe(df6)
else:
    st.warning("Table 'food_listings' missing.")
    
# 7. Most common food types available
st.subheader("7. Most Common Food Types Available")
if table_exists("food_listings"):
    q7 = "SELECT Food_Type, COUNT(*) AS Count FROM food_listings"
    if selected_food_type != "All":
        q7 += f" WHERE Food_Type = '{selected_food_type}'"
    q7 += " GROUP BY Food_Type ORDER BY Count DESC"
    df7 = pd.read_sql(q7, engine)
    st.dataframe(df7)
else:
    st.warning("Table 'food_listings' missing.")

# 8. Number of food claims per food item
st.subheader("8. Number of Claims per Food Item")
if table_exists("claims") and table_exists("food_listings"):
    q8 = """
    SELECT c.Food_ID, f.Food_Name, COUNT(*) AS Claims FROM claims c
    JOIN food_listings f ON c.Food_ID = f.Food_ID
    """
    conditions = []
    if selected_food_type != "All":
        conditions.append(f"f.Food_Type = '{selected_food_type}'")
    if selected_meal_type != "All":
        conditions.append(f"f.Meal_Type = '{selected_meal_type}'")
    if selected_location != "All":
        conditions.append(f"f.Location = '{selected_location}'")
    
    if conditions:
        q8 += " WHERE " + " AND ".join(conditions)
        
    q8 += " GROUP BY c.Food_ID, f.Food_Name ORDER BY Claims DESC"
    df8 = pd.read_sql(q8, engine)
    st.dataframe(df8)
else:
    st.warning("Tables 'claims' or 'food_listings' missing.")

# 9. Provider with highest number of completed food claims
st.subheader("9. Provider with Highest Number of Completed Food Claims")
if all(table_exists(t) for t in ["providers", "food_listings", "claims"]):
    q9 = """
    SELECT p.Name, COUNT(c.Claim_ID) AS Completed_Claims
    FROM providers p
    JOIN food_listings f ON p.Provider_ID = f.Provider_ID
    JOIN claims c ON f.Food_ID = c.Food_ID
    WHERE c.Status = 'Completed'
    """
    q9_filtered = apply_filters_to_query(q9, selected_city, selected_location, selected_provider_type, selected_food_type, selected_meal_type)
    
    q9_final = q9_filtered + " GROUP BY p.Name ORDER BY Completed_Claims DESC LIMIT 5"
    df9 = pd.read_sql(q9_final, engine)
    st.dataframe(df9)
else:
    st.warning("Tables 'providers', 'food_listings' or 'claims' missing.")

# 10. Percentage of food claims by status
st.subheader("10. Food Claims Status Percentage")
if table_exists("claims") and table_exists("food_listings"):
    base_query = """
    SELECT c.Status, COUNT(*) AS Count 
    FROM claims c
    JOIN food_listings f ON c.Food_ID = f.Food_ID
    """
    query_with_filters = apply_filters_to_query(base_query, selected_city, selected_location, selected_provider_type, selected_food_type, selected_meal_type)
    query_with_filters += " GROUP BY c.Status"
    
    df10 = pd.read_sql(query_with_filters, engine)
    total = df10['Count'].sum()
    if total > 0:
        df10['Percentage'] = (df10['Count'] / total) * 100
        st.dataframe(df10)

        # Pie chart
        fig, ax = plt.subplots()
        ax.pie(df10['Count'], labels=df10['Status'], autopct='%1.1f%%', startangle=90)
        ax.axis('equal')
        st.pyplot(fig)
    else:
        st.info("No claims found for the selected filters.")
else:
    st.warning("Tables 'claims' or 'food_listings' missing.")


# 11. Average quantity of food claimed per receiver
st.subheader("11. Average Quantity of Food Claimed Per Receiver")
if all(table_exists(t) for t in ["receivers", "claims", "food_listings"]):
    q11 = """
    SELECT r.Name, AVG(f.Quantity) AS Avg_Quantity_Claimed
    FROM receivers r
    JOIN claims c ON r.Receiver_ID = c.Receiver_ID
    JOIN food_listings f ON c.Food_ID = f.Food_ID
    """
    q11_filtered = apply_filters_to_query(q11, selected_city, selected_location, selected_provider_type, selected_food_type, selected_meal_type)
    
    q11_final = q11_filtered + " GROUP BY r.Name ORDER BY Avg_Quantity_Claimed DESC LIMIT 10"
    df11 = pd.read_sql(q11_final, engine)
    st.dataframe(df11)
else:
    st.warning("Tables 'receivers', 'claims' or 'food_listings' missing.")

# 12. Meal type claimed the most
st.subheader("12. Most Claimed Meal Type")
if all(table_exists(t) for t in ["claims", "food_listings"]):
    q12 = """
    SELECT f.Meal_Type, COUNT(*) AS Claim_Count
    FROM claims c
    JOIN food_listings f ON c.Food_ID = f.Food_ID
    """
    q12_filtered = apply_filters_to_query(q12, selected_city, selected_location, selected_provider_type, selected_food_type, selected_meal_type)

    q12_final = q12_filtered + " GROUP BY f.Meal_Type ORDER BY Claim_Count DESC"
    df12 = pd.read_sql(q12_final, engine)
    st.dataframe(df12)
else:
    st.warning("Tables 'claims' or 'food_listings' missing.")

# 13. Total quantity of food donated by each provider
st.subheader("13. Total Food Quantity Donated by Each Provider")
if all(table_exists(t) for t in ["providers", "food_listings"]):
    q13 = """
    SELECT p.Name, SUM(f.Quantity) AS Total_Quantity
    FROM providers p
    JOIN food_listings f ON p.Provider_ID = f.Provider_ID
    """
    q13_filtered = apply_filters_to_query(q13, selected_city, selected_location, selected_provider_type, selected_food_type, selected_meal_type)
    
    q13_final = q13_filtered + " GROUP BY p.Name ORDER BY Total_Quantity DESC LIMIT 10"
    df13 = pd.read_sql(q13_final, engine)
    st.dataframe(df13)
else:
    st.warning("Tables 'providers' or 'food_listings' missing.")

# 14. Food listings filtered by filters
st.subheader("14. Food Listings (Filtered)")
if all(table_exists(t) for t in ["providers", "food_listings"]):
    q14 = """
    SELECT f.Food_ID, f.Food_Name, f.Quantity, f.Expiry_Date, p.Name AS Provider_Name, f.Location, f.Food_Type, f.Meal_Type
    FROM food_listings f
    JOIN providers p ON f.Provider_ID = p.Provider_ID
    """
    q14_final = apply_filters_to_query(q14, selected_city, selected_location, selected_provider_type, selected_food_type, selected_meal_type)
    df14 = pd.read_sql(q14_final, engine)
    st.dataframe(df14)
else:
    st.warning("Tables 'providers' or 'food_listings' missing.")

# 15. Claims filtered by filters
st.subheader("15. Food Claims (Filtered)")
if all(table_exists(t) for t in ["claims", "food_listings", "receivers", "providers"]):
    q15 = """
    SELECT c.Claim_ID, f.Food_Name, r.Name AS Receiver_Name, c.Status, c.Timestamp
    FROM claims c
    JOIN food_listings f ON c.Food_ID = f.Food_ID
    JOIN receivers r ON c.Receiver_ID = r.Receiver_ID
    JOIN providers p ON f.Provider_ID = p.Provider_ID
    """
    q15_final = apply_filters_to_query(q15, selected_city, selected_location, selected_provider_type, selected_food_type, selected_meal_type)
    df15 = pd.read_sql(q15_final, engine)
    st.dataframe(df15)
else:
    st.warning("One or more required tables for claims missing.")

st.markdown("---")
st.info("End of queries.")
