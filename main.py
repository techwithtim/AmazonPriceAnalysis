import streamlit as st
from typing import Optional

from src.db import Database
from src.llm import analyze_competition
from src.services import scrape_and_store_product, fetch_and_store_competitors



def render_header() -> None:
    st.title("Amazon Competitor Analysis")
    st.caption("Simple Streamlit app using Oxylabs Web Scraper API, TinyDB, and LangChain")


def render_inputs() -> tuple[str, str, str]:
    asin = st.text_input("ASIN", placeholder="e.g., B0CX23V2ZK")
    geo = st.text_input("Zip/Postal Code", value="90210")
    domain = st.selectbox("Amazon domain", [
        "com", "ca", "co.uk", "de", "fr", "it", "es", "ae"
    ], index=0)
    return asin.strip(), geo.strip(), domain


def render_product_card(product: dict) -> None:
    with st.container(border=True):
        cols = st.columns([1, 2])
        
        # Image column
        try:
            images = product.get("images", [])
            if images and len(images) > 0:
                cols[0].image(images[0], width=200)
            else:
                cols[0].write("No image available")
        except Exception as e:
            cols[0].write("Error loading image")
            cols[0].write(f"URL: {images[0] if images else 'No URL'}")
            
        # Info column
        with cols[1]:
            st.subheader(product.get("title") or product["asin"])
            info_cols = st.columns(3)
            currency = product.get('currency', '')
            price = product.get('price', '-')
            info_cols[0].metric("Price", f"{currency} {price}" if currency else str(price))
            info_cols[1].write(f"Brand: {product.get('brand', '-')}")
            info_cols[2].write(f"Stock: {product.get('stock', '-')}")
            
            # Show domain and location info
            domain_info = f"amazon.{product.get('amazon_domain', 'com')}"
            geo_info = product.get('geo_location', '-')
            st.caption(f"Domain: {domain_info} | Location: {geo_info}")
            
            st.write(product.get("url", ""))
            if st.button("Start competitor analysis", key=f"analyze_{product['asin']}"):
                st.session_state["analyzing_asin"] = product["asin"]


def main() -> None:
    st.set_page_config(page_title="Amazon Competitor Analysis", page_icon="🛒", layout="wide")
    render_header()
    asin, geo, domain = render_inputs()

    if st.button("Scrape product") and asin:
        with st.spinner("Scraping product..."):
            scrape_and_store_product(asin=asin, geo_location=geo, domain=domain)
        st.success("Product scraped.")

    db = Database()
    products = db.get_all_products()
    if products:
        st.divider()
        st.subheader("Scraped products")
        
        # Pagination
        items_per_page = 5
        total_pages = (len(products) + items_per_page - 1) // items_per_page
        
        col1, col2, col3 = st.columns([2, 3, 2])
        with col2:
            page = st.number_input("Page", min_value=1, max_value=total_pages, value=1) - 1
            
        start_idx = page * items_per_page
        end_idx = min(start_idx + items_per_page, len(products))
        
        st.write(f"Showing {start_idx + 1}-{end_idx} of {len(products)} products")
        
        for p in products[start_idx:end_idx]:
            render_product_card(p)

    selected_asin: Optional[str] = st.session_state.get("analyzing_asin")
    if selected_asin:
        st.divider()
        st.subheader(f"Competitor analysis for {selected_asin}")
        
        # Check if we already have competitors for this product
        db = Database()
        existing_comps = db.search_products({"parent_asin": selected_asin})
        
        if not existing_comps:
            # Only fetch competitors if we don't have any
            with st.spinner("Searching competitors..."):
                comps = fetch_and_store_competitors(
                    parent_asin=selected_asin,
                    domain=domain,
                    geo_location=geo,
                    pages=2,
                )
            st.success(f"Found {len(comps)} competitors.")
        else:
            st.info(f"Found {len(existing_comps)} existing competitors.")
            
        col1, col2 = st.columns([3, 1])
        with col2:
            if st.button("Refresh competitors"):
                with st.spinner("Refreshing competitor data..."):
                    comps = fetch_and_store_competitors(
                        parent_asin=selected_asin,
                        domain=domain,
                        geo_location=geo,
                        pages=2,
                    )
                st.success(f"Found {len(comps)} competitors.")
        
        with col1:
            if st.button("Analyze with LLM", type="primary"):
                with st.spinner("Running LLM analysis..."):
                    analysis_text = analyze_competition(parent_asin=selected_asin)
                    st.markdown(analysis_text)


if __name__ == "__main__":
    main()
