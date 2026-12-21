import streamlit as st
import os
import pax_db
from github_csv import GitHubCSV
from scraper import Scraper
from price_calculator import PriceCalculator
from pax_db import PAXDatabase

ORGANIZATION_TIME_KORPUS = 1.5
ORGANIZATION_TIME_OTHERS = 20
KORPUS_CONNECTION_TIME = 2.5
KORPUS_FITTING_TIME = 3.5

MASTER_W_C = 60
MASTER_W_R = 100
ANFAHRTSPAUSCHALE = 30
INSTALLER_W_C = 16
INSTALLER_W_R = 32

MASTER_TO_INSTALLER = 1.1
INSTALLER_TO_MAX = 1.2

MIN_THRESHOLD = 0.65
MAX_THRESHOLD = 0.75
MIN_SERVICE_FEE = 60

st.set_page_config(
    page_title="Price Calculator",
    page_icon="docs/logo.png",
    layout="wide"
)

st.markdown(
    """
    <style>
    [data-testid="stExpander"] summary p {
        font-size: 1.5rem;
        font-weight: 600;
        line-height: 1.3;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Title of the app
st.title("Price Calculator")

# Secrets stay on the server; environment variables are also supported.
try:
    github_settings = dict(st.secrets.get("github", {}))
except FileNotFoundError:
    github_settings = {}

github_settings = {
    key: os.environ.get(key) or github_settings.get(key, "")
    for key in ("GITHUB_TOKEN", "GITHUB_REPOSITORY", "GITHUB_BRANCH")
}
try:
    pax_db.github_store = GitHubCSV(
        github_settings["GITHUB_TOKEN"],
        github_settings["GITHUB_REPOSITORY"],
        github_settings["GITHUB_BRANCH"],
    ) if any(github_settings.values()) else None
    pax_db.not_found_github_store = GitHubCSV(
        github_settings["GITHUB_TOKEN"],
        github_settings["GITHUB_REPOSITORY"],
        github_settings["GITHUB_BRANCH"],
        path=pax_db.NOT_FOUND_ARTICLES_PATH,
    ) if any(github_settings.values()) else None
    pax_db.refresh_items()
except Exception as error:
    st.error(f"Could not load the price database: {error}")
    st.stop()

scraper = Scraper()

price_calculator = PriceCalculator()

# Adding a text input box
pax_code = st.text_input("Enter your PAX Code:")

if 'pax_code' not in st.session_state:
    st.session_state.pax_code = ''

if st.button("Enter"):

    # Action to be performed when the button is clicked
    if len(pax_code) <= 8:
        try:
            st.session_state.pax_code = pax_code

            data = scraper.fetch_ikea_data(pax_code)
            results = scraper.write_data_to_table(pax_code, data)
            st.write(f"Item Codes and Quantities in PAX Design with code: {pax_code}")
            results.index = range(1, len(results) + 1)
            st.dataframe(results)
            time, price_2, korpus_count, article_count = price_calculator.calculate_prices(results)
            time = round(time)
            price_2 = round(price_2)

            st.write(f"Time without korpus calc: {time}")

            # Take organization time into account
            #organization_time = ((article_count - korpus_count) * 0.1) + (korpus_count * 1.5) + 20
            organization_time = (korpus_count * ORGANIZATION_TIME_KORPUS) + ORGANIZATION_TIME_OTHERS
            st.write(f"Article start time: {organization_time} minutes, article count: {article_count}")
            organization_time = organization_time/60

            # Take korpus connection time into account
            time = time + ((korpus_count - 1) * KORPUS_CONNECTION_TIME)

            # Take korpus fitting time into account
            time = time + (korpus_count * KORPUS_FITTING_TIME)

            st.write(f"Korpus count: {korpus_count}")
            st.write(f"COST:  {time} min COST 2:  {price_2} €")

            master_hour = round(time / 60, 2)
            st.write(f"Time to install for master: {master_hour + organization_time} hour")
            master_wage_c = round((master_hour + organization_time) * MASTER_W_C, 2)
            master_wage_r = round((master_hour + organization_time) * MASTER_W_R + ANFAHRTSPAUSCHALE, 2)
            st.write(f"Master wage c: {master_wage_c}, Master wage r: {master_wage_r}")

            # Installer time calculation
            installer_ideal_hour = round(master_hour * MASTER_TO_INSTALLER + organization_time, 2)
            st.write(f"Ideal time to install for installer: {installer_ideal_hour} hour")

            installer_max_hour = round(installer_ideal_hour * INSTALLER_TO_MAX, 2)
            st.write(f"Maximum time to install for installer: {installer_max_hour} hour")

            installer_wage_c = round(installer_max_hour * INSTALLER_W_C, 2)
            installer_wage_r = round(installer_max_hour * INSTALLER_W_R, 2)
            st.write(f"Installer wage c: {installer_wage_c}, Installer wage r: {installer_wage_r}")

            # Final price calculation
            min_price = price_2 * MIN_THRESHOLD
            max_price = price_2 * MAX_THRESHOLD

            if installer_wage_r >= max_price:
                installer_wage_r = max_price
                st.write(f"Wage is greater than 75%, it is set to 75%.")
            elif installer_wage_r > min_price:
                st.write(f"Wage is in between 65% and 75%.")
                new_wage = installer_wage_r + MIN_SERVICE_FEE
                if new_wage >= max_price:
                    installer_wage_r = max_price
                else:
                    installer_wage_r = new_wage
            elif installer_wage_r <= min_price:
                st.write(f"Wage is smaller than 65%.")
                new_wage = installer_wage_r * 2
                if new_wage >= min_price:
                    installer_wage_r = min_price
                else:
                    installer_wage_r = new_wage

            st.write(f"Updated installer wage r: {installer_wage_r}")


        except RuntimeError as e:
            st.error(str(e))
        except Exception as e:
            print(e)
            st.write("Not a correct PAX code. Please check your order!")
    else:
        st.write("Not a correct PAX code. Please check your order!")


st.write('')
st.write('')
st.write('')
st.write('')
st.write('')


def display_category_value(values):
    if values.dropna().empty:
        return "Not set"
    if values.nunique(dropna=False) > 1:
        return "Varies by item"
    return str(values.iloc[0])


item_column, category_column = st.columns(2)

# Apply changes before rendering the read-only defaults in Add an Item.
with category_column.expander("Update Category Time and Price", expanded=False):
    category_to_update = st.selectbox("Category:", pax_db.category_list, key="category_to_update")
    current_values = st.empty()
    with st.form(f"update_category_{category_to_update}", clear_on_submit=True):
        st.caption("Changes apply to every item in this category. Leave a field blank to keep its values.")
        new_time = st.text_input("New Time (minutes):")
        new_price = st.text_input("New Price:")
        save_category = st.form_submit_button("Update Category")

    if save_category:
        try:
            result = PAXDatabase.update_category(
                category_to_update, time=new_time.strip() or None, price=new_price.strip() or None
            )
            if result == "Success":
                destination = "GitHub" if pax_db.github_store else "the local CSV"
                st.success(f"Updated {category_to_update} in {destination}.")
            else:
                st.error(result)
        except Exception as e:
            st.error(f"Category not updated: {e}")

    selected_items = pax_db.pax_df.loc[pax_db.pax_df["Category"] == category_to_update]
    with current_values.container():
        st.write(f"Current Time (minutes): {display_category_value(selected_items['Time'])}")
        st.write(f"Current Price: {display_category_value(selected_items['Price'])}")

with item_column.expander("Add an Item", expanded=False):

    category = st.selectbox("Category:", pax_db.category_list)
    category_items = pax_db.pax_df.loc[pax_db.pax_df["Category"] == category]
    category_times = category_items["Time"].dropna()
    category_prices = category_items["Price"].dropna()
    default_time = float(category_times.iloc[0]) if not category_times.empty else 0.0
    category_price = float(category_prices.iloc[0]) if not category_prices.empty else 0.0

    with st.form("add_item_form"):
        description = st.text_input("Description:")
        code = st.text_input("Code:")
        st.text_input("Time (minutes):", value=str(default_time), disabled=True)
        st.text_input("Price:", value=str(category_price), disabled=True)
        save_item = st.form_submit_button("Save Item")

    if save_item:
        try:
            result = PAXDatabase.add_new_item(
                category, description, code, time=default_time, price=category_price
            )

            if result == "Success":
                st.success("Item saved to GitHub." if pax_db.github_store else "Item saved locally.")
            else:
                st.error(result)

        except Exception as e:
            st.error(f"Item not saved: {e}")

with item_column.expander("Delete an Item", expanded=False):
    with st.form("delete_item_form"):
        code_to_delete = st.text_input("Code:", key="code_to_delete")
        delete_item = st.form_submit_button("Delete Item")

    if delete_item:
        try:
            result = PAXDatabase.delete_item(code_to_delete)
            if result == "Success":
                destination = "GitHub" if pax_db.github_store else "the local CSV"
                st.success(f"Item deleted from {destination}.")
            else:
                st.error(result)
        except Exception as e:
            st.error(f"Item not deleted: {e}")
