from typing import TypedDict, List, Optional, Annotated
import operator
from langchain_core.messages import AnyMessage, BaseMessage, HumanMessage, AIMessage
from langgraph.graph import StateGraph, END

# Define State
class SearchParams(TypedDict):
    query: Optional[str]
    category: Optional[str]
    budget_range: Optional[tuple[float, float]]
    colors: List[str]
    brands: List[str]
    sort_by: Optional[str]

class ShoppingState(TypedDict):
    messages: Annotated[List[AnyMessage], operator.add]
    user_id: str
    user_preferences: dict
    current_intent: Optional[str]
    clarification_attempts: int
    search_params: SearchParams
    last_search_results: List[dict]
    focused_product_id: Optional[str]
    UI_component: Optional[str]

# --- NODES ---

def intent_analyzer(state: ShoppingState):
    # Logic to analyze intent using LLM
    # mock logic for structure
    last_msg = state['messages'][-1].content.lower()
    intent = "DISCOVER"
    if "cart" in last_msg: intent = "CART"
    elif "detail" in last_msg: intent = "DETAILS"
    return {"current_intent": intent}

def profile_loader(state: ShoppingState):
    # Load profile
    return {"user_preferences": {"style": "classic"}}

def search_parameter_extractor(state: ShoppingState):
    # Extract entities
    return {"search_params": {"category": "bags"}} # Mock update

def product_retriever(state: ShoppingState):
    # Tool call
    return {"last_search_results": [{"id": "1", "name": "Bag"}]}

def recommendation_ranker(state: ShoppingState):
    return {"UI_component": "carousel"}

def query_clarifier(state: ShoppingState):
    return {"messages": [AIMessage(content="Could you be more specific?")]}

def product_detail_fetcher(state: ShoppingState):
    return {"last_search_results": []} # update with details

def response_generator(state: ShoppingState):
    return {"messages": [AIMessage(content="Here is what I found.")]}

def cart_manager(state: ShoppingState):
    return {"messages": [AIMessage(content="Added to cart.")]}

# --- EDGE LOGIC ---

def router(state: ShoppingState):
    intent = state['current_intent']
    if intent == "DISCOVER": return "search_parameter_extractor"
    if intent == "CART": return "cart_manager"
    if intent == "DETAILS": return "product_detail_fetcher"
    return "response_generator"

def search_check(state: ShoppingState):
    if state['search_params'].get('category'):
        return "product_retriever"
    return "query_clarifier"

# --- GRAPH BUILD ---

workflow = StateGraph(ShoppingState)

workflow.add_node("profile_loader", profile_loader)
workflow.add_node("intent_analyzer", intent_analyzer)
workflow.add_node("search_parameter_extractor", search_parameter_extractor)
workflow.add_node("product_retriever", product_retriever)
workflow.add_node("query_clarifier", query_clarifier)
workflow.add_node("recommendation_ranker", recommendation_ranker)
workflow.add_node("response_generator", response_generator)
workflow.add_node("product_detail_fetcher", product_detail_fetcher)
workflow.add_node("cart_manager", cart_manager)

workflow.set_entry_point("profile_loader")
workflow.add_edge("profile_loader", "intent_analyzer")

workflow.add_conditional_edges(
    "intent_analyzer",
    router,
    {
        "search_parameter_extractor": "search_parameter_extractor",
        "cart_manager": "cart_manager",
        "product_detail_fetcher": "product_detail_fetcher",
        "response_generator": "response_generator"
    }
)

workflow.add_conditional_edges(
    "search_parameter_extractor",
    search_check,
    {
        "product_retriever": "product_retriever",
        "query_clarifier": "query_clarifier"
    }
)

workflow.add_edge("product_retriever", "recommendation_ranker")
workflow.add_edge("recommendation_ranker", "response_generator")
workflow.add_edge("cart_manager", END)
workflow.add_edge("product_detail_fetcher", "response_generator")
workflow.add_edge("response_generator", END)
workflow.add_edge("query_clarifier", END)

app = workflow.compile()
