import streamlit as st
import sys
import os

# Ensure backend can be imported
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.agent import ShoppingAgent

st.set_page_config(page_title="AI Fashion Assistant", layout="wide")

# Custom CSS for styling
st.markdown("""
<style>
    .product-card {
        background-color: #f0f2f6;
        padding: 20px;
        border-radius: 10px;
        margin: 10px 0;
        border: 1px solid #e0e0e0;
    }
    .price-tag {
        color: #2e7d32;
        font-weight: bold;
        font-size: 1.2em;
    }
    .stChatInput {
        position: fixed;
        bottom: 3rem;
    }
</style>
""", unsafe_allow_html=True)

# Initialize Session State
if "messages" not in st.session_state:
    st.session_state.messages = []

if "agent" not in st.session_state:
    st.session_state.agent = ShoppingAgent(user_id="user_123")
    # Initial greeting
    st.session_state.messages.append({"role": "assistant", "content": "Hello! I'm your AI Stylist. I can help you find the perfect bag, watch, or jewelry. What are you looking for today?"})

# Sidebar - User Context & Cart
with st.sidebar:
    st.header("🛍️ Shopping Cart")
    cart_items = st.session_state.agent.state.cart
    if cart_items:
        total = 0
        for item in cart_items:
            st.markdown(f"**{item['name']}** - ${item['price']}")
            total += item['price']
        st.markdown("---")
        st.markdown(f"**Total: ${total:.2f}**")
        if st.button("Checkout"):
            st.success("Proceeding to checkout...")
    else:
        st.info("Your cart is empty.")

    st.markdown("---")
    st.header("👤 Profile")
    st.text("User: Guest")
    st.text("Style: Modern Minimalist")

# Main Chat Interface
st.title("✨ AI Fashion Accessory Assistant")

# Display Messages
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# User Input
if prompt := st.chat_input("Ask for bags, watches, etc..."):
    # Add user message
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Agent Run
    with st.spinner("Thinking..."):
        response_text, ui_signal = st.session_state.agent.run(prompt)
    
    # Add assistant message
    st.session_state.messages.append({"role": "assistant", "content": response_text})
    with st.chat_message("assistant"):
        st.markdown(response_text)
        
        # UI Component Rendering logic
        if ui_signal == "carousel":
            results = st.session_state.agent.state.last_search_results
            if results:
                st.markdown("### Suggested Items")
                cols = st.columns(min(3, len(results)))
                for idx, product in enumerate(results[:3]):
                    with cols[idx]:
                        with st.container(border=True): # New container styling
                            st.subheader(product['name'])
                            st.caption(f"{product['brand']} • {product['category']}")
                            st.markdown(f"<p class='price-tag'>${product['price']}</p>", unsafe_allow_html=True)
                            st.write(product['description'])
                            if st.button("Add to Cart", key=f"add_{product['id']}_{len(st.session_state.messages)}"):
                                # Hacky way to simulate a cart add via UI button press context
                                # ideally this sends a message back to agent
                                st.session_state.agent.state.cart.append(product)
                                st.rerun()

        elif ui_signal == "cart_toast":
             st.toast("Item added to cart!", icon="🛒")
