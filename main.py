
import streamlit as st
from tavily import TavilyClient
import dotenv
import re
from urllib.parse import urlparse


# -----------------------------
# Page Configuration
# -----------------------------
st.set_page_config(
    page_title="Hardware Search App",
    layout="wide"
)


# -----------------------------
# Session State
# -----------------------------
if "cart" not in st.session_state:
    st.session_state.cart = []

if 'approved_domains' not in st.session_state:
    st.session_state.approved_domains = []

if "search_results" not in st.session_state:
    st.session_state.search_results = []

if "selected_parts" not in st.session_state:
    st.session_state.selected_parts = set()

if "search_number" not in st.session_state:
    st.session_state.search_number = 0




# -----------------------------
# Extract Website Name Using Regex
# -----------------------------
def extract_website(url: str) -> str:

    if not url or url == "N/A":
        return "N/A"

    domain = urlparse(url).netloc.lower()

    # Remove www. and extract primary domain name
    match = re.search(
        r"(?:www\.)?([a-zA-Z0-9-]+)\.",
        domain
    )

    if match:
        return match.group(1)

    return domain


# -----------------------------
# Tavily Search Function
# -----------------------------
def find_parts(query: str, max_results: int = 20):

    dotenv.load_dotenv()

    api_key = dotenv.get_key(
        dotenv.find_dotenv(),
        "TAVILY_API_KEY"
    )

    if not api_key:
        st.error(
            "TAVILY_API_KEY environment variable is missing."
        )
        return []

    tavily = TavilyClient(api_key=api_key)

    response = tavily.search(
        query=query,
        max_results=max_results,
        include_images=True
    )

    results = response.get("results", [])
    images = response.get("images", [])

    # Extract image URLs
    image_urls = []

    for image in images:

        if isinstance(image, str):
            image_urls.append(image)

        elif isinstance(image, dict):

            image_url = (
                image.get("url")
                or image.get("image_url")
            )

            if image_url:
                image_urls.append(image_url)

    # Assign images to search results
    for index, result in enumerate(results):

        result["image_url"] = (
            result.get("image_url")
            or (
                image_urls[index]
                if index < len(image_urls)
                else None
            )
            or "https://placehold.co/150x150?text=No+Image"
        )

    return results


# -----------------------------
# Synchronize Shopping Cart
# -----------------------------
def sync_cart():

    editor_state = st.session_state.parts_editor

    edited_rows = editor_state.get("edited_rows", {})

    # Process checkbox changes
    for index, changes in edited_rows.items():

        if "Add to Cart" not in changes:
            continue

        part = st.session_state.search_results[index]

        product_url = part.get("url", "N/A")

        # Identify product
        existing_item = next(
            (
                item for item in st.session_state.cart
                if item["URL"] == product_url
            ),
            None
        )

        # -----------------------------
        # Checkbox Checked
        # -----------------------------
        if changes["Add to Cart"] is True:

            st.session_state.selected_parts.add(index)

            # Add product if not already in cart
            if existing_item is None:

                st.session_state.cart.append({

                    "Title": part.get("title", "N/A"),

                    "Price": part.get("price", "N/A"),

                    "URL": product_url,

                    "Website": extract_website(product_url),

                    "Image": part.get("image_url")

                })

        # -----------------------------
        # Checkbox Unchecked
        # -----------------------------
        elif changes["Add to Cart"] is False:

            st.session_state.selected_parts.discard(index)

            if existing_item is not None:
                st.session_state.cart.remove(existing_item)


# -----------------------------
# Streamlit App Header
# -----------------------------
st.title("Hardware Parts Search")

shopping_cart, search_section = st.columns([1, 2])


# =====================================================
# SHOPPING CART
# =====================================================
with shopping_cart:

    st.header("Shopping Cart")

    if st.session_state.cart:

        for index, item in enumerate(st.session_state.cart):

            with st.container(border=True):

                st.image(
                    item["Image"],
                    width=100
                )

                st.write(f"**{item['Title']}**")

                st.write(f"Price: {item['Price']}")

                st.write(f"Website: {item['Website']}")

                st.link_button(
                    "View Product",
                    item["URL"]
                )

                if st.button(
                    "Remove",
                    key=f"remove_{index}"
                ):

                    # Remove product
                    removed_url = item["URL"]

                    st.session_state.cart.pop(index)

                    # Find corresponding search result
                    for result_index, result in enumerate(
                        st.session_state.search_results
                    ):

                        if result.get("url", "N/A") == removed_url:

                            st.session_state.selected_parts.discard(
                                result_index
                            )

                    # Reset editor state to synchronize checkboxes
                    st.session_state.pop("parts_editor", None)

                    st.rerun()

        st.divider()

        st.write(
            f"**Total Items: {len(st.session_state.cart)}**"
        )

        if st.button(
            "Clear Cart",
            use_container_width=True
        ):

            st.session_state.cart = []
            st.session_state.selected_parts = set()

            st.session_state.pop("parts_editor", None)

            st.rerun()

    else:

        st.info("Your shopping cart is empty.")


# =====================================================
# SEARCH SECTION
# =====================================================
with search_section:

    st.text_area(
        "Enter a description of the parts you are looking for:",
        height=150,
        key="query_input"
    )

    # -----------------------------
    # Search Button
    # -----------------------------
    if st.button("Search", use_container_width=True):

        query = st.session_state.query_input

        if query:

            with st.spinner("Searching for hardware parts..."):

                new_results = find_parts(query)

                st.session_state.search_results = new_results

                # Reset previous editor selections
                st.session_state.selected_parts = set()

                # Increment search identifier
                st.session_state.search_number += 1

                # Remove old editor widget state
                st.session_state.pop("parts_editor", None)

        else:

            st.warning(
                "Please enter a description for your search."
            )

    results = st.session_state.search_results


    # =====================================================
    # DISPLAY SEARCH RESULTS
    # =====================================================
    if results:

        st.subheader("Search Results")

        table_data = []

        for index, result in enumerate(results):

            product_url = result.get("url", "N/A")

            table_data.append({

                "Title": result.get("title", "N/A"),

                "Price": result.get("price", "N/A"),

                "URL": product_url,

                "Website": extract_website(product_url),

                "Image": result.get(
                    "image_url",
                    "https://placehold.co/150x150?text=No+Image"
                ),

                "Add to Cart": index in st.session_state.selected_parts

            })


        # -----------------------------
        # Data Editor
        # -----------------------------
        st.data_editor(

            table_data,

            key="parts_editor",

            on_change=sync_cart,

            column_config={

                "Add to Cart": st.column_config.CheckboxColumn(
                    "Add to Cart",
                    help="Select to add this part to your cart",
                    default=False
                ),

                "Title": st.column_config.TextColumn(
                    "Part Name",
                    width="large"
                ),

                "Price": st.column_config.TextColumn(
                    "Price"
                ),

                "URL": st.column_config.LinkColumn(
                    "Product URL",
                    display_text="View Product"
                ),

                "Website": st.column_config.TextColumn(
                    "Website",
                    width="small"
                ),

                "Image": st.column_config.ImageColumn(
                    "Product Image",
                    help="Image retrieved from Tavily",
                    width="medium"
                )

            },

            hide_index=True,

            use_container_width=True,

            disabled=[
                "Title",
                "Price",
                "URL",
                "Website",
                "Image"
            ]

        )

    else:

        st.info(
            "Enter a search description to find hardware parts."
        )
