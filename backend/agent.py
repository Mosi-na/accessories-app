import json
import logging
import requests
from typing import Dict, List, Optional, Any

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("agent")

# --- CONFIGURATION ---
API_KEY = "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"
API_URL = "https://openrouter.ai/api/v1/chat/completions"

# --- MOCK DATA LOADING ---
def load_products():
    try:
        with open("c:/antigravity/accessories app/data/products.json", "r") as f:
            return json.load(f)
    except FileNotFoundError:
        return []

PRODUCTS = load_products()

# --- LLM CLIENT ---
class LLMClient:
    def chat(self, messages: List[Dict], temperature=0.7) -> str:
        headers = {
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:5000", # Specific to OpenRouter
        }
        data = {
            "model": "openai/gpt-3.5-turbo", # Or whichever model the key supports, defaulting to generic
            "messages": messages,
            "temperature": temperature
        }
        try:
            response = requests.post(API_URL, headers=headers, json=data)
            response.raise_for_status()
            return response.json()['choices'][0]['message']['content']
        except Exception as e:
            logger.error(f"LLM API Error: {e}")
            return "I apologize, but I'm having trouble connecting to my brain right now."

# --- STATE DEFINITION ---
class AgentState:
    def __init__(self, user_id: str):
        self.messages: List[Dict[str, str]] = [] 
        self.user_id: str = user_id
        self.user_preferences: Dict[str, Any] = {}
        self.current_intent: Optional[str] = None
        self.search_params: Dict[str, Any] = {
            "query": None, "category": None, "budget_max": None, "color": None
        }
        self.last_search_results: List[Dict] = []
        self.focused_product_id: Optional[str] = None
        self.ui_component: Optional[str] = None
        self.cart: List[Dict] = []

    def add_message(self, role: str, content: str):
        self.messages.append({"role": role, "content": content})

# --- NODES (FUNCTIONS) ---

class ShoppingAgent:
    def __init__(self, user_id: str = "guest"):
        self.state = AgentState(user_id)
        self.llm = LLMClient()
    
    def run(self, user_message: str):
        """Main graph execution loop"""
        self.state.add_message("user", user_message)
        self.state.ui_component = None 
        
        # 1. Intent Analyzer (using LLM)
        self._intent_analyzer()
        
        # 2. Router Logic
        if self.state.current_intent == "DISCOVER":
            self._search_parameter_extractor() # Can use LLM or Heuristics
            self._product_retriever()
            self._recommendation_ranker()
            self._response_generator()
            
        elif self.state.current_intent == "DETAILS":
            self._product_detail_fetcher()
            self._response_generator()
            
        elif self.state.current_intent == "CART":
            self._cart_manager()
            
        else: # CHITCHAT or FALLBACK
            self._response_generator()
            
        return self.state.messages[-1]["content"], self.state.ui_component

    def _intent_analyzer(self):
        # Using LLM to classify intent
        prompt = f"""
        Analyze the following user message for a shopping assistant.
        Classify intent into one of: [DISCOVER, DETAILS, CART, CHITCHAT].
        
        DISCOVER: User wants to find products (show me..., searching for..., I need...).
        DETAILS: User asks about specific product spec (size, material, price of this...).
        CART: User wants to buy or add to cart.
        CHITCHAT: Greeting or irrelevant.
        
        User Message: "{self.state.messages[-1]['content']}"
        
        Return ONLY the classification word.
        """
        response = self.llm.chat([{"role": "user", "content": prompt}], temperature=0.0).strip().upper()
        
        # Fallback safety
        if response not in ["DISCOVER", "DETAILS", "CART", "CHITCHAT"]:
            response = "CHITCHAT"
            
        self.state.current_intent = response
        logger.info(f"Intent detected: {self.state.current_intent}")

    def _search_parameter_extractor(self):
        # Hybrid Approach: Naive extraction for demo speed + LLM for complexity if needed
        # We will use simple heuristics for reliability here and pass full context to LLM later
        msg = self.state.messages[-1]["content"].lower()
        updates = {}
        if "bag" in msg: updates["category"] = "bags"
        if "watch" in msg: updates["category"] = "watches"
        if "glass" in msg: updates["category"] = "sunglasses"
        if "jewel" in msg or "earring" in msg: updates["category"] = "jewelry"
        
        import re
        price_match = re.search(r'\$(\d+)', msg)
        if price_match:
            updates["budget_max"] = float(price_match.group(1))

        self.state.search_params.update(updates)

    def _product_retriever(self):
        params = self.state.search_params
        results = []
        for p in PRODUCTS:
            score = 0
            if params["category"] and getattr(params["category"], "lower", lambda: "")() in p["category"].lower():
                score += 1
            if params["budget_max"] and p["price"] <= params["budget_max"]:
                score += 1
            
            # Simple keyword match
            query_words = self.state.messages[-1]["content"].lower().split()
            if any(w in p["name"].lower() for w in query_words):
                score += 0.5
            if score > 0:
                results.append(p)
        
        self.state.last_search_results = results[:5] 

    def _recommendation_ranker(self):
        if self.state.last_search_results:
            self.state.ui_component = "carousel"

    def _product_detail_fetcher(self):
        # We assume context from last search if ID not explicit
        if not self.state.focused_product_id and self.state.last_search_results:
            self.state.focused_product_id = self.state.last_search_results[0]['id']

    def _cart_manager(self):
        # Extract product name to add
        msg = self.state.messages[-1]["content"].lower()
        product_to_add = None
        
        # Try to find product in message
        for p in PRODUCTS:
            if p['name'].lower() in msg:
                product_to_add = p
                break
        
        # Fallback to last search result
        if not product_to_add and self.state.last_search_results:
            product_to_add = self.state.last_search_results[0]
            
        if product_to_add:
            self.state.cart.append(product_to_add)
            self.state.add_message("assistant", f"I've added the **{product_to_add['name']}** to your cart! 🛒")
            self.state.ui_component = "cart_toast"
        else:
            self.state.add_message("assistant", "I couldn't figure out which item to add. Could you be more specific?")

    def _response_generator(self):
        intent = self.state.current_intent
        
        # Construct context for LLM
        context_str = ""
        if self.state.last_search_results:
            context_str = "Found Products: " + json.dumps([{k: v for k,v in p.items() if k != 'image'} for p in self.state.last_search_results])
        
        system_prompt = """
        You are 'LuxeBot', a premium shopping assistant for fashion accessories.
        Tone: Helpful, Stylish, Concise (under 50 words).
        Use markdown for bolding product names.
        """
        
        user_prompt = f"""
        User Message: "{self.state.messages[-1]['content']}"
        Current Intent: {intent}
        Context Data: {context_str}
        
        Generate a response.
        If Products found: Briefly recommend the top one and mention others.
        If No Products: Ask for clarification or different criteria.
        If ChitChat: Be friendly and guide to shopping.
        """
        
        response = self.llm.chat([
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ])
        
        self.state.add_message("assistant", response)
