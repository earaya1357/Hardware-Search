
import streamlit as st
from tavily import TavilyClient
import re
from urllib.parse import urlparse


# =====================================================
# PAGE CONFIGURATION
# =====================================================

st.set_page_config(
    page_title="Hardware Search App",
    layout="wide",
    initial_sidebar_state="collapsed"
)


# =====================================================
# SESSION STATE
# =====================================================

if "cart" not in st.session_state:
    st.session_state.cart = []

if "approved_domains" not in st.session_state:
    st.session_state.approved_domains = [
        "www.mcmaster.com",
        "www.digikey.com",
        "www.mouser.com",
        "www.newark.com",
        "www.rs-online.com",
        "www.amazon.com",
        "www.sparkfun.com",
        "www.adafruit.com"
    ]

if "search_results" not in st.session_state:
    st.session_state.search_results = []

if "selected_parts" not in st.session_state:
    st.session_state.selected_parts = set()

if "search_number" not in st.session_state:
    st.session_state.search_number = 0


# =====================================================
# DOMAIN VALIDATION
# =====================================================

def is_approved_domain(url: str) -> bool:

    if not isinstance(url, str) or not url or url == "N/A":
        return False

    try:

        parsed_url = urlparse(url)

        # Only allow HTTP and HTTPS
        if parsed_url.scheme not in ("http", "https"):
            return False

        hostname = (parsed_url.hostname or "").lower().rstrip(".")

        if not hostname:
            return False

        # Retrieve approved domains
        approved_domains = [
            domain.strip().lower().rstrip(".")
            for domain in st.session_state.approved_domains
            if domain.strip()
        ]

        # Block everything if no approved domains exist
        if not approved_domains:
            return False

        # Exact domain or legitimate subdomain matching
        return any(
            hostname == domain or
            hostname.endswith("." + domain)
            for domain in approved_domains
        )

    except (ValueError, AttributeError):

        return False


# =====================================================
# EXTRACT WEBSITE NAME
# =====================================================

def extract_website(url: str) -> str:

    if not is_approved_domain(url):
        return "N/A"

    domain = urlparse(url).hostname.lower()

    match = re.search(
        r"(?:www\.)?([a-zA-Z0-9-]+)\.",
        domain
    )

    if match:
        return match.group(1)

    return domain


def get_tavily_api_key() -> str | None:

    try:
        api_key = st.secrets["TAVILY_API_KEY"]
    except KeyError:
        return None

    if not isinstance(api_key, str) or not api_key.strip():
        return None

    return api_key.strip()


# =====================================================
# SIDEBAR CONFIGURATION
# =====================================================

with st.sidebar:

    st.header("Approved Domains")

    approved_domains_input = st.text_area(
        "Enter approved domains (one per line):",
        value="\n".join(st.session_state.approved_domains),
        height=200
    )

    # Update approved domains
    st.session_state.approved_domains = [
        domain.strip().lower()
        for domain in approved_domains_input.splitlines()
        if domain.strip()
    ]

    st.divider()

    st.header("Tavily API Key")

    st.caption(
        "API key is loaded from Streamlit secrets."
    )

    if st.button("Check API Key"):

        if get_tavily_api_key():
            st.success("Tavily API key is configured.")
        else:
            st.error(
                "TAVILY_API_KEY is missing from Streamlit secrets."
            )


# =====================================================
# TAVILY SEARCH FUNCTION
# =====================================================

def find_parts(query: str, max_results: int = 20):

    # Retrieve API key
    api_key = get_tavily_api_key()
    if not api_key:

        st.error(
            "TAVILY_API_KEY is missing. "
            "Please configure Streamlit secrets."
        )

        return []

    # Validate approved domains
    approved_domains = [
        domain.strip().lower().rstrip(".")
        for domain in st.session_state.approved_domains
        if domain.strip()
    ]

    # Block searches without approved domains
    if not approved_domains:

        st.error(
            "No approved domains configured. Search blocked."
        )

        return []

    # Initialize Tavily
    tavily = TavilyClient(api_key=api_key)

    try:

        response = tavily.search(
            query=query,
            max_results=max_results,
            domains=approved_domains,
            include_images=True
        )

    except Exception as e:

        st.error(f"Tavily search failed: {e}")

        return []

    results = response.get("results", [])
    images = response.get("images", [])

    # -------------------------------------------------
    # FILTER SEARCH RESULTS
    # -------------------------------------------------

    approved_results = []

    for result in results:

        product_url = result.get("url", "")

        if is_approved_domain(product_url):

            approved_results.append(result)

    # -------------------------------------------------
    # FILTER IMAGE URLS
    # -------------------------------------------------

    approved_image_urls = []

    for image in images:

        if isinstance(image, str):

            image_url = image

        elif isinstance(image, dict):

            image_url = (
                image.get("url")
                or image.get("image_url")
            )

        else:

            continue

        if image_url and is_approved_domain(image_url):

            approved_image_urls.append(image_url)

    # -------------------------------------------------
    # ASSIGN VALIDATED IMAGES TO RESULTS
    # -------------------------------------------------

    for index, result in enumerate(approved_results):

        existing_image = result.get("image_url")

        # Validate existing image URL
        if not is_approved_domain(existing_image):

            existing_image = None

        # Assign approved image if available
        if existing_image:

            result["image_url"] = existing_image

        elif index < len(approved_image_urls):

            result["image_url"] = approved_image_urls[index]

        else:

            result["image_url"] = (
                "https://placehold.co/150x150?text=No+Image"
            )

    return approved_results


# =====================================================
# SYNCHRONIZE SHOPPING CART
# =====================================================

def sync_cart():

    editor_state = st.session_state.parts_editor

    edited_rows = editor_state.get("edited_rows", {})

    for index, changes in edited_rows.items():

        if "Add to Cart" not in changes:
            continue

        if index >= len(st.session_state.search_results):
            continue

        part = st.session_state.search_results[index]

        product_url = part.get("url", "")

        # Validate URL before adding to cart
        if not is_approved_domain(product_url):

            st.warning(
                "This product URL is not from an approved domain."
            )

            continue

        existing_item = next(
            (
                item for item in st.session_state.cart
                if item["URL"] == product_url
            ),
            None
        )

        # ---------------------------------------------
        # CHECKBOX SELECTED
        # ---------------------------------------------

        if changes["Add to Cart"] is True:

            st.session_state.selected_parts.add(index)

            if existing_item is None:

                image_url = part.get("image_url")

                # Validate image before storing
                if not is_approved_domain(image_url):

                    image_url = (
                        "https://placehold.co/150x150?text=No+Image"
                    )

                st.session_state.cart.append({

                    "Title": part.get("title", "N/A"),

                    "Price": part.get("price", "N/A"),

                    "URL": product_url,

                    "Website": extract_website(product_url),

                    "Image": image_url

                })

        # ---------------------------------------------
        # CHECKBOX UNSELECTED
        # ---------------------------------------------

        elif changes["Add to Cart"] is False:

            st.session_state.selected_parts.discard(index)

            if existing_item is not None:

                st.session_state.cart.remove(existing_item)


# =====================================================
# APPLICATION HEADER
# =====================================================

st.title("Hardware Parts Search")

shopping_cart, search_section = st.columns([1, 2])


# =====================================================
# SHOPPING CART
# =====================================================

with shopping_cart:

    st.header("Shopping Cart")

    if st.session_state.cart:

        for index, item in enumerate(st.session_state.cart):

            # Revalidate cart URL before displaying
            if not is_approved_domain(item.get("URL", "")):

                st.session_state.cart.pop(index)

                st.rerun()

            with st.container(border=True):

                image_url = item.get("Image")

                if not is_approved_domain(image_url):

                    image_url = (
                        "https://placehold.co/150x150?text=No+Image"
                    )

                st.image(
                    image_url,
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

                    removed_url = item["URL"]

                    st.session_state.cart.pop(index)

                    # Synchronize selected products
                    for result_index, result in enumerate(
                        st.session_state.search_results
                    ):

                        if result.get("url") == removed_url:

                            st.session_state.selected_parts.discard(
                                result_index
                            )

                    st.session_state.pop(
                        "parts_editor",
                        None
                    )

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

            st.session_state.pop(
                "parts_editor",
                None
            )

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

    # ---------------------------------------------
    # SEARCH BUTTON
    # ---------------------------------------------

    if st.button(
        "Search",
        use_container_width=True
    ):

        query = st.session_state.query_input.strip()

        if query:

            if not st.session_state.approved_domains:

                st.error(
                    "Please configure at least one approved domain."
                )

            else:

                with st.spinner(
                    "Searching approved hardware websites..."
                ):

                    new_results = find_parts(query)

                    st.session_state.search_results = new_results

                    # Reset previous selections
                    st.session_state.selected_parts = set()

                    # Increment search identifier
                    st.session_state.search_number += 1

                    # Reset editor
                    st.session_state.pop(
                        "parts_editor",
                        None
                    )

        else:

            st.warning(
                "Please enter a description for your search."
            )

    results = st.session_state.search_results

    # =================================================
    # DISPLAY SEARCH RESULTS
    # =================================================

    if results:

        st.subheader("Search Results")

        table_data = []

        for index, result in enumerate(results):

            product_url = result.get("url", "")

            # Final URL validation before displaying
            if not is_approved_domain(product_url):
                continue

            image_url = result.get("image_url")

            if not is_approved_domain(image_url):

                image_url = (
                    "https://placehold.co/150x150?text=No+Image"
                )

            table_data.append({

                "Title": result.get("title", "N/A"),

                "Price": result.get("price", "N/A"),

                "URL": product_url,

                "Website": extract_website(product_url),

                "Image": image_url,

                "Add to Cart": (
                    index in st.session_state.selected_parts
                )

            })

        # ---------------------------------------------
        # DATA EDITOR
        # ---------------------------------------------

        if table_data:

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
                "No results were found from your approved websites."
            )

    else:

        st.info(
            "Enter a search description to find hardware parts."
        )
