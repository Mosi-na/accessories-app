from flask import Flask, render_template, request, jsonify
import sys
import os
import json

# Ensure backend acts as package root or path is straightforward
# Adjust path to find agent.py
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.agent import ShoppingAgent

app = Flask(__name__, template_folder="../frontend/templates", static_folder="../frontend/static")

# Store agent in global variable for simple localized session (not production safe but good for demo)
# In production, use session dict or lookup by session_id
AGENTS = {}

# Load Products for the Store View
try:
    with open("c:/antigravity/accessories app/data/products.json", "r") as f:
        PRODUCT_CATALOG = json.load(f)
except FileNotFoundError:
    PRODUCT_CATALOG = []

@app.route("/")
def home():
    return render_template("home.html")

@app.route("/shop")
def shop():
    return render_template("shop.html", products=PRODUCT_CATALOG)

@app.route("/chat", methods=["POST"])
def chat():
    data = request.json
    user_msg = data.get("message")
    user_id = data.get("user_id", "guest")
    
    if user_id not in AGENTS:
        AGENTS[user_id] = ShoppingAgent(user_id)
    
    agent = AGENTS[user_id]
    
    response_text, ui_signal = agent.run(user_msg)
    
    # Get any structured data needed for UI
    payload = {
        "text": response_text,
        "ui": ui_signal,
        "data": {}
    }
    
    if ui_signal == "carousel":
        payload["data"]["products"] = agent.state.last_search_results[:3]
    elif ui_signal == "cart_toast":
        payload["data"]["cart_count"] = len(agent.state.cart)
        
    return jsonify(payload)

if __name__ == "__main__":
    app.run(port=5000, debug=True)
