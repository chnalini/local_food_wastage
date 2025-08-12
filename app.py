import streamlit as st
import pandas as pd
import sqlalchemy
import os
from sqlalchemy import text
import matplotlib.pyplot as plt

# --- Page Configuration ---
st.set_page_config(
    page_title="Local Food Wastage Management System",
    page_icon="🍔",
    layout="wide",
)

# --- DB Connection and Table Creation ---
engine = sqlalchemy.create_engine('sqlite:///food_waste.db')

# Define table_exists first
def table_exists(table_name):
    """Checks if a given table exists in the database."""
    query = text(f"SELECT name FROM sqlite_master WHERE type='table' AND name='{table_name}';")
    with engine.connect() as conn:
        result = conn.execute(query).fetchone()
    return result is not None

# IMPORTANT: Adjust this path to where your CSV files are located.
# For this code to run, you need to have a `data` folder with the CSV files.
CSV_FOLDER = os.path.join(os.getcwd(), 'data')

def create_tables_if_missing():
    """Creates database tables from CSVs if they don't already exist."""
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
                try:
                    df = pd.read_csv(csv_path)
                    df.to_sql(table, engine, if_exists='replace', index=False)
                    st.success(f"Table '{table}' created from {csv_file}")
                except Exception as e:
                    st.error(f"Error creating table '{table}' from '{csv_file}': {e}")
            else:
                st.error(f"CSV file for table '{table}' not found at {csv_path}. Please create the 'data' directory and place the necessary CSVs inside.")

# Create tables if they don't exist
create_tables_if_missing()

# --- Sidebar Navigation ---
st.sidebar.title("Navigation")
page = st.sidebar.radio("Go to:", [
    "Project Introduction",
    "View Tables",
    "CRUD Operations",
    "SQL Queries & Visualization",
    "Learner SQL Queries"
])

# --- Helper function to dynamically apply filters ---
def apply_filters_to_query(query, selected_city, selected_location, selected_provider_type, selected_food_type, selected_meal_type):
    """
    Adds WHERE clauses to a SQL query based on selected sidebar filters.
    
    This function was fixed to avoid adding filters for tables that are not present
    in the query, which was causing the "no such column" error.
    """
    conditions = []
    
    # Detect which aliases are present in the query
    has_provider_alias = 'p.' in query
    has_receiver_alias = 'r.' in query
    has_food_listing_alias = 'f.' in query

    # Apply filters based on detected aliases
    if selected_city != "All":
        if has_provider_alias:
            conditions.append(f"p.City = '{selected_city}'")
        if has_receiver_alias:
            conditions.append(f"r.City = '{selected_city}'")
            
    if selected_provider_type != "All" and has_provider_alias:
        conditions.append(f"p.Type = '{selected_provider_type}'")
        
    if selected_location != "All" and has_food_listing_alias:
        conditions.append(f"f.Location = '{selected_location}'")
        
    if selected_food_type != "All" and has_food_listing_alias:
        conditions.append(f"f.Food_Type = '{selected_food_type}'")
        
    if selected_meal_type != "All" and has_food_listing_alias:
        conditions.append(f"f.Meal_Type = '{selected_meal_type}'")

    if conditions:
        # Join conditions with 'AND' and append to the query
        if 'WHERE' in query.upper():
            query += " AND " + " AND ".join(conditions)
        else:
            query += " WHERE " + " AND ".join(conditions)
            
    return query

# --- Main App Logic based on Navigation ---

if page == "Project Introduction":
    st.title("Project Introduction")
    st.header("Local Food Wastage Management System")
    st.markdown("---")
    st.markdown(
        """
        The Local Food Wastage Management System is a comprehensive digital platform designed to reduce food waste and enhance food security within communities. Its primary function is to connect food providers with surplus food to organizations and individuals in need.

        This system leverages a structured database to manage key entities: providers (e.g., restaurants, grocery stores), receivers (e.g., food banks, shelters), food listings, and claims. By facilitating the efficient redistribution of excess food, the platform not only prevents good food from being discarded but also contributes to environmental sustainability and local social welfare. It provides a transparent and data-driven approach to food recovery, enabling users to track donations, analyze trends, and measure the program's impact.
        """
    )

elif page == "View Tables":
    st.subheader("View and Filter Database Tables")
    st.markdown("Select a table below and use the filters on the left to explore the data.")

    # Get a list of all tables in the database
    tables_in_db = ["providers", "receivers", "food_listings", "claims"]
    
    selected_table = st.selectbox("Select a table to view", tables_in_db)
    
    if selected_table and table_exists(selected_table):
        # Load the entire table to get filter options
        df_all = pd.read_sql(f"SELECT * FROM {selected_table}", engine)
        
        # Display filters in the sidebar for the selected table
        with st.sidebar:
            st.markdown("---")
            st.header(f"Filters for '{selected_table}'")
            
            # Dynamically create filters for non-numeric columns with few unique values
            filter_conditions = []
            for col in df_all.columns:
                if df_all[col].dtype == 'object' and df_all[col].nunique() < 20:
                    unique_values = df_all[col].dropna().unique().tolist()
                    selected_values = st.multiselect(
                        f"Filter by '{col}'",
                        options=unique_values,
                        default=[]
                    )
                    if selected_values:
                        # Construct a SQL IN clause
                        values_str = ', '.join([f"'{v}'" for v in selected_values])
                        filter_conditions.append(f"{col} IN ({values_str})")

        # Construct the filtered query
        where_clause = ""
        if filter_conditions:
            where_clause = " WHERE " + " AND ".join(filter_conditions)
            
        final_query = f"SELECT * FROM {selected_table}{where_clause}"
        
        try:
            df_filtered = pd.read_sql(final_query, engine)
            st.dataframe(df_filtered, use_container_width=True)
            st.info(f"Showing {len(df_filtered)} of {len(df_all)} records.")
        except Exception as e:
            st.error(f"Error filtering data: {e}")
            
    else:
        st.warning(f"Table '{selected_table}' does not exist or has not been selected.")

elif page == "CRUD Operations":
    st.subheader("Manage Food Data")
    
    action = st.selectbox("Choose an Action", ["Add", "Update", "Delete"])
    
    st.markdown("---")

    if action == "Add":
        st.markdown("### Add a New Food Listing")
        
        with st.form("add_food_listing_form", clear_on_submit=True):
            if table_exists("providers"):
                provider_df = pd.read_sql("SELECT Provider_ID, Name FROM providers", engine)
                provider_dict = dict(zip(provider_df['Name'], provider_df['Provider_ID']))
                provider_names = list(provider_dict.keys())
                selected_provider_name = st.selectbox("Select Provider", options=provider_names)
                selected_provider_id = provider_dict.get(selected_provider_name)
            else:
                st.warning("Providers table not found. Cannot add new listings.")
                selected_provider_id = None
            
            food_name = st.text_input("Food Name")
            quantity = st.number_input("Quantity", min_value=1, step=1)
            location = st.text_input("Location")
            food_type = st.text_input("Food Type")
            meal_type = st.text_input("Meal Type")
            
            submitted = st.form_submit_button("Add Food")
            
            if submitted and selected_provider_id:
                if food_name and quantity and location and food_type and meal_type:
                    try:
                        max_id_query = "SELECT MAX(Food_ID) FROM food_listings"
                        with engine.connect() as conn:
                            max_id_result = conn.execute(text(max_id_query)).scalar()
                        new_food_id = (int(max_id_result) if max_id_result else 0) + 1
                        
                        with engine.connect() as conn:
                            query = text("""
                                INSERT INTO food_listings (Food_ID, Provider_ID, Food_Name, Quantity, Location, Food_Type, Meal_Type, Listing_Date, Expiry_Date)
                                VALUES (:food_id, :provider_id, :food_name, :quantity, :location, :food_type, :meal_type, :listing_date, :expiry_date)
                            """)
                            conn.execute(query, {
                                'food_id': new_food_id,
                                'provider_id': selected_provider_id,
                                'food_name': food_name,
                                'quantity': quantity,
                                'location': location,
                                'food_type': food_type,
                                'meal_type': meal_type,
                                'listing_date': pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S'),
                                'expiry_date': (pd.Timestamp.now() + pd.DateOffset(days=1)).strftime('%Y-%m-%d %H:%M:%S')
                            })
                            conn.commit()
                        st.success(f"New food listing '{food_name}' added successfully!")
                    except Exception as e:
                        st.error(f"Error adding new listing: {e}")
                else:
                    st.error("Please fill in all fields.")

    elif action == "Update":
        st.markdown("### Update a Food Listing")
        
        if table_exists("food_listings"):
            food_df = pd.read_sql("SELECT Food_ID, Food_Name FROM food_listings", engine)
            if not food_df.empty:
                food_id_options = food_df['Food_ID'].tolist()
                selected_food_id = st.selectbox("Select Food Listing to Update", options=food_id_options)
                
                # Fetch current data for the selected Food_ID
                current_data_query = text(f"SELECT * FROM food_listings WHERE Food_ID = :food_id")
                with engine.connect() as conn:
                    current_data = pd.read_sql(current_data_query, conn, params={'food_id': selected_food_id}).iloc[0]

                with st.form("update_food_listing_form"):
                    new_food_name = st.text_input("New Food Name", value=current_data['Food_Name'])
                    new_quantity = st.number_input("New Quantity", min_value=1, step=1, value=current_data['Quantity'])
                    new_location = st.text_input("New Location", value=current_data['Location'])
                    
                    update_submitted = st.form_submit_button("Update Food")
                    
                    if update_submitted:
                        try:
                            with engine.connect() as conn:
                                update_query = text("""
                                    UPDATE food_listings SET Food_Name = :food_name, Quantity = :quantity, Location = :location
                                    WHERE Food_ID = :food_id
                                """)
                                conn.execute(update_query, {
                                    'food_name': new_food_name,
                                    'quantity': new_quantity,
                                    'location': new_location,
                                    'food_id': selected_food_id
                                })
                                conn.commit()
                            st.success(f"Food listing with ID {selected_food_id} updated successfully!")
                        except Exception as e:
                            st.error(f"Error updating listing: {e}")
            else:
                st.warning("No food listings found to update.")
        else:
            st.warning("Food_listings table not found.")

    elif action == "Delete":
        st.markdown("### Delete a Food Listing")
        
        if table_exists("food_listings"):
            food_df = pd.read_sql("SELECT Food_ID, Food_Name FROM food_listings", engine)
            if not food_df.empty:
                food_id_options = food_df['Food_ID'].tolist()
                selected_food_id_to_delete = st.selectbox("Select Food Listing to Delete", options=food_id_options)
                
                delete_submitted = st.button("Delete Food Listing")
                
                if delete_submitted:
                    try:
                        with engine.connect() as conn:
                            delete_query = text("DELETE FROM food_listings WHERE Food_ID = :food_id")
                            conn.execute(delete_query, {'food_id': selected_food_id_to_delete})
                            conn.commit()
                        st.success(f"Food listing with ID {selected_food_id_to_delete} deleted successfully!")
                        st.experimental_rerun()
                    except Exception as e:
                        st.error(f"Error deleting listing: {e}")
            else:
                st.warning("No food listings found to delete.")
        else:
            st.warning("Food_listings table not found.")

elif page == "SQL Queries & Visualization":
    st.subheader("SQL Queries & Visualization Dashboard")

    # --- Query Selector ---
    query_options = {
        "1": "1. Number of food providers and receivers by city",
        "2": "2. Food provider types contribution",
        "3": "3. Contact info of food providers in a specific city",
        "4": "4. Receivers who have claimed the most food",
        "5": "5. Total quantity of food available from all providers",
        "6": "6. City with highest number of food listings",
        "7": "7. Most common food types available",
        "8": "8. Number of food claims per food item",
        "9": "9. Provider with highest number of completed food claims",
        "10": "10. Percentage of food claims by status",
        "11": "11. Average quantity of food claimed per receiver",
        "12": "12. Meal type claimed the most",
        "13": "13. Total quantity of food donated by each provider",
        "14": "14. Food listings (filtered)",
        "15": "15. Food claims (filtered)",
    }
    selected_query_number = st.selectbox("Select a Query to view:", options=list(query_options.keys()), format_func=lambda x: query_options[x])
    
    st.markdown("Use the filters on the left to dynamically explore the data.")

    # --- Filters in Sidebar ---
    with st.sidebar:
        st.header("Filters")
        
        cities, cities_food, provider_types, food_types, meal_types = [], [], [], [], []

        if table_exists("providers"):
            cities = pd.read_sql("SELECT DISTINCT City FROM providers WHERE City IS NOT NULL", engine)['City'].tolist()
            provider_types = pd.read_sql("SELECT DISTINCT Type FROM providers WHERE Type IS NOT NULL", engine)['Type'].tolist()

        if table_exists("food_listings"):
            cities_food = pd.read_sql("SELECT DISTINCT Location FROM food_listings WHERE Location IS NOT NULL", engine)['Location'].tolist()
            food_types = pd.read_sql("SELECT DISTINCT Food_Type FROM food_listings WHERE Food_Type IS NOT NULL", engine)['Food_Type'].tolist()
            meal_types = pd.read_sql("SELECT DISTINCT Meal_Type FROM food_listings WHERE Meal_Type IS NOT NULL", engine)['Meal_Type'].tolist()

        selected_city = st.selectbox("Select Provider/Receiver City", options=["All"] + sorted(list(set(cities + cities_food))))
        selected_location = st.selectbox("Select Food Location", options=["All"] + sorted(cities_food))
        selected_provider_type = st.selectbox("Select Provider Type", options=["All"] + sorted(provider_types))
        selected_food_type = st.selectbox("Select Food Type", options=["All"] + sorted(food_types))
        selected_meal_type = st.selectbox("Select Meal Type", options=["All"] + sorted(meal_types))

    st.markdown("---")

    # --- Display Selected Query ---

    if selected_query_number == "1":
        st.subheader("1. Number of Food Providers and Receivers by City")
        if table_exists("providers") and table_exists("receivers"):
            q1_providers = "SELECT City, COUNT(*) AS Provider_Count FROM providers"
            if selected_city != "All":
                q1_providers += f" WHERE City = '{selected_city}'"
            q1_providers += " GROUP BY City"
            
            q1_receivers = "SELECT City, COUNT(*) AS Receiver_Count FROM receivers"
            if selected_city != "All":
                q1_receivers += f" WHERE City = '{selected_city}'"
            q1_receivers += " GROUP BY City"
            
            df_providers = pd.read_sql(q1_providers, engine)
            df_receivers = pd.read_sql(q1_receivers, engine)
            st.write("Providers per City:")
            st.dataframe(df_providers)
            st.write("Receivers per City:")
            st.dataframe(df_receivers)
            
            if not df_providers.empty and not df_receivers.empty:
                df_combined = pd.merge(df_providers, df_receivers, on='City', how='outer').fillna(0)
                st.bar_chart(df_combined, x='City', y=['Provider_Count', 'Receiver_Count'])
        else:
            st.warning("Tables 'providers' or 'receivers' missing.")

    elif selected_query_number == "2":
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
            if not df2.empty:
                st.bar_chart(df2.set_index('Type'))
        else:
            st.warning("Tables 'providers' or 'food_listings' missing.")

    elif selected_query_number == "3":
        st.subheader(f"3. Contact Info of Providers in City: {selected_city if selected_city != 'All' else 'All Cities'}")
        if table_exists("providers"):
            q3 = "SELECT Name, Contact, City FROM providers p"
            q3_final = apply_filters_to_query(q3, selected_city, None, selected_provider_type, None, None)
            df3 = pd.read_sql(q3_final, engine)
            st.dataframe(df3)
        else:
            st.warning("Table 'providers' missing.")

    elif selected_query_number == "4":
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

    elif selected_query_number == "5":
        st.subheader("5. Total Quantity of Food Available")
        if table_exists("food_listings"):
            q5 = "SELECT SUM(Quantity) AS Total_Food_Quantity FROM food_listings f"
            q5_final = apply_filters_to_query(q5, None, selected_location, None, selected_food_type, selected_meal_type)

            df5 = pd.read_sql(q5_final, engine)
            if not df5.empty and df5['Total_Food_Quantity'][0]:
                st.metric(label="Total Food Quantity Available", value=df5['Total_Food_Quantity'][0])
            else:
                st.info("No food listings found for the selected filters.")
        else:
            st.warning("Table 'food_listings' missing.")

    elif selected_query_number == "6":
        st.subheader("6. City with Highest Number of Food Listings")
        if table_exists("food_listings"):
            q6 = "SELECT Location, COUNT(*) AS Listings FROM food_listings f"
            q6_final = apply_filters_to_query(q6, None, selected_location, None, None, None)
            q6_final += " GROUP BY Location ORDER BY Listings DESC LIMIT 1"
            df6 = pd.read_sql(q6_final, engine)
            st.dataframe(df6)
        else:
            st.warning("Table 'food_listings' missing.")
        
    elif selected_query_number == "7":
        st.subheader("7. Most Common Food Types Available")
        if table_exists("food_listings"):
            q7 = "SELECT Food_Type, COUNT(*) AS Count FROM food_listings f"
            q7_final = apply_filters_to_query(q7, None, selected_location, None, selected_food_type, selected_meal_type)
            q7_final += " GROUP BY Food_Type ORDER BY Count DESC"
            df7 = pd.read_sql(q7_final, engine)
            st.dataframe(df7)
            if not df7.empty:
                st.bar_chart(df7.set_index('Food_Type'))
        else:
            st.warning("Table 'food_listings' missing.")

    elif selected_query_number == "8":
        st.subheader("8. Number of Claims per Food Item")
        if all(table_exists(t) for t in ["claims", "food_listings"]):
            q8 = """
            SELECT c.Food_ID, f.Food_Name, COUNT(*) AS Claims FROM claims c
            JOIN food_listings f ON c.Food_ID = f.Food_ID
            """
            q8_filtered = apply_filters_to_query(q8, None, selected_location, None, selected_food_type, selected_meal_type)
                
            q8_final = q8_filtered + " GROUP BY c.Food_ID, f.Food_Name ORDER BY Claims DESC"
            df8 = pd.read_sql(q8_final, engine)
            st.dataframe(df8)
        else:
            st.warning("Tables 'claims' or 'food_listings' missing.")

    elif selected_query_number == "9":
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

    elif selected_query_number == "10":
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

                # Pie chart with bright custom colors
                fig, ax = plt.subplots()
                bright_colors = ['#FF5733', '#33FF57', '#3357FF', '#FF33A1']
                
                ax.pie(df10['Count'], labels=df10['Status'], autopct='%1.1f%%', startangle=90, colors=bright_colors[:len(df10)])
                ax.axis('equal')
                st.pyplot(fig)
            else:
                st.info("No claims found for the selected filters.")
        else:
            st.warning("Tables 'claims' or 'food_listings' missing.")

    elif selected_query_number == "11":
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

    elif selected_query_number == "12":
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
            if not df12.empty:
                st.bar_chart(df12.set_index('Meal_Type'))
        else:
            st.warning("Tables 'claims' or 'food_listings' missing.")

    elif selected_query_number == "13":
        st.subheader("13. Total quantity of food donated by each provider")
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

    elif selected_query_number == "14":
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

    elif selected_query_number == "15":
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
    
elif page == "Learner SQL Queries":
    st.subheader("Learner SQL Queries")
    st.markdown("This section provides a few simple SQL queries to help you get started with the database.")
    st.markdown("---")
    
    st.markdown("#### 1. View all data from the `providers` table")
    st.code("SELECT * FROM providers;", language="sql")
    st.markdown("This query uses `SELECT *` to retrieve all columns and `FROM` to specify the table.")
    if table_exists("providers"):
        st.dataframe(pd.read_sql("SELECT * FROM providers LIMIT 5", engine), use_container_width=True)
    
    st.markdown("#### 2. Find providers of a specific type (e.g., 'Restaurant')")
    st.code("SELECT Name, City FROM providers WHERE Type = 'Restaurant';", language="sql")
    st.markdown("The `WHERE` clause filters the rows to only show providers with a `Type` of 'Restaurant'.")
    if table_exists("providers"):
        st.dataframe(pd.read_sql("SELECT Name, City FROM providers WHERE Type = 'Restaurant' LIMIT 5", engine), use_container_width=True)
        
    st.markdown("#### 3. Count the number of food listings for each food type")
    st.code("SELECT Food_Type, COUNT(Food_ID) AS TotalListings FROM food_listings GROUP BY Food_Type;", language="sql")
    st.markdown("This query uses `COUNT()` to count listings and `GROUP BY` to perform the count for each unique `Food_Type`.")
    if table_exists("food_listings"):
        st.dataframe(pd.read_sql("SELECT Food_Type, COUNT(Food_ID) AS TotalListings FROM food_listings GROUP BY Food_Type", engine), use_container_width=True)
