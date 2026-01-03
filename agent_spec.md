# LangGraph AI Shopping Assistant Specification

> [!NOTE]
> This document serves as the architectural blueprint for the AI Shopping Assistant logic. It is designed to be directly implemented using LangGraph and LangChain.

## 1. Assistant Role & Scope

**Purpose**
The AI Shopping Assistant is a conversational agent designed to guide users through the discovery and purchase of fashion accessories (bags, jewelry, watches, sunglasses, belts). It acts as a knowledgeable personal stylist that bridges the gap between searching and buying.

**Capabilities**
*   **CAN**: Understand natural language queries ("show me gold aviator sunglasses"), filter by complex attributes (price, brand, material), specific product details, compare up to 3 items, manage the shopping cart (add/remove), and explain *why* a product was recommended.
*   **CANNOT**: Process financial transactions (handoff only), access device hardware (camera for try-on), shipping logistics tracking, or negotiate prices.

**System Assumptions**
*   **Product Catalog API**: Available with hybrid search (keyword + vector) and filtering.
*   **User Profile API**: Provides user ID, name, and style preferences.
*   **Cart API**: Stateless API endpoint for session-based cart management.

---

## 2. State Definition

The `AgentState` is the global shared memory for the graph execution.

```python
from typing import TypedDict, List, Optional, Annotated
from langchain_core.messages import AnyMessage
import operator

class SearchParams(TypedDict):
    query: Optional[str]
    category: Optional[str]
    budget_range: Optional[tuple[float, float]]
    colors: List[str]
    brands: List[str]
    sort_by: Optional[str]

class ShoppingState(TypedDict):
    # Core conversation history (messages are appended)
    messages: Annotated[List[AnyMessage], operator.add]
    
    # User Context
    user_id: str
    user_preferences: dict  # Loaded from profile
    
    # Intent & Flow Control
    current_intent: Optional[str]  # e.g., "DISCOVER", "REFINE", "DETAILS", "CART", "CHECKOUT"
    clarification_attempts: int    # For loop limiting
    
    # Search Context
    search_params: SearchParams
    last_search_results: List[dict] # Cache of products found
    focused_product_id: Optional[str] # For detailed questions
    
    # Output Control
    UI_component: Optional[str] # e.g., "carousel", "detail_view", "cart_summary"
```

**Required vs. Optional**
*   `messages` and `user_id` are **Required**.
*   `search_params` is initialized empty but progressively filled.
*   `current_intent` is recalculated each turn.

---

## 3. Graph Nodes

### 1. `intent_analyzer`
*   **Responsibility**: Analyzes the latest user message to determine the primary goal. Differentiates between broad discovery ("looking for a watch"), refinement ("make it cheaper"), specific details ("is it waterproof?"), and cart actions.
*   **Inputs**: `messages`
*   **Outputs**: `current_intent`, `focused_product_id` (if context implies)

### 2. `profile_loader`
*   **Responsibility**: Fetches user style preferences if not already in state. Runs once at start or when needed.
*   **Inputs**: `user_id`
*   **Outputs**: `user_preferences`

### 3. `search_parameter_extractor`
*   **Responsibility**: Extracts entities and filters from the user's natural language and updates the structured `search_params`. Merges new info with existing params (e.g., user says "red" -> adds to existing "bag" category).
*   **Inputs**: `messages`, `search_params`
*   **Outputs**: `search_params`

### 4. `query_clarifier`
*   **Responsibility**: Generates a polite question to resolve ambiguity if `search_params` are too vague (e.g., User says "I want a gift").
*   **Inputs**: `messages`
*   **Outputs**: `messages` (Question response), `clarification_attempts` (increment)

### 5. `product_retriever` (Tool Node)
*   **Responsibility**: Executes the search against the `Product Catalog API` using `search_params`.
*   **Inputs**: `search_params`
*   **Outputs**: `last_search_results` (Top N items)

### 6. `recommendation_ranker`
*   **Responsibility**: Re-ranks retrieval results based on `user_preferences` and generates a logic-based "why" for the top pick.
*   **Inputs**: `last_search_results`, `user_preferences`
*   **Outputs**: `last_search_results` (Sorted), `UI_component`="carousel"

### 7. `product_detail_fetcher` (Tool Node)
*   **Responsibility**: Fetches full specs for `focused_product_id` when user asks specific questions.
*   **Inputs**: `focused_product_id`
*   **Outputs**: `last_search_results` (Single item detail)

### 8. `response_generator`
*   **Responsibility**: Synthesizes the final natural language response using the context of results.
*   **Inputs**: `last_search_results`, `messages`
*   **Outputs**: `messages` (Final answer)

### 9. `cart_manager` (Tool Node)
*   **Responsibility**: Adds/Removes items via `Cart API`.
*   **Inputs**: `focused_product_id` OR inferred ID, action (add/remove)
*   **Outputs**: `messages` (Confirmation), `UI_component`="cart_toast"

---

## 4. Transitions & Control Flow

### Entry Point
`START` -> `profile_loader` -> `intent_analyzer`

### Conditional Logic (Router)
From `intent_analyzer`:

1.  **Case: Discovery / Search** (`intent="DISCOVER"`)
    *   Target: `search_parameter_extractor`
2.  **Case: Refinement** (`intent="REFINE"`)
    *   Target: `search_parameter_extractor`
3.  **Case: Specific Details** (`intent="DETAILS"`)
    *   Target: `product_detail_fetcher`
    *   *Condition*: `focused_product_id` must be resolvable. If not -> `query_clarifier`.
4.  **Case: Cart Action** (`intent="CART"`)
    *   Target: `cart_manager`
5.  **Case: Ambiguous / Chit-chat**
    *   Target: `response_generator`

### Sub-loops (Refinement)
From `search_parameter_extractor`:
*   **Check**: Are parameters sufficient? (e.g., is `category` known?)
    *   Yes -> `product_retriever`
    *   No -> `query_clarifier`

From `product_retriever`:
*   Target: `recommendation_ranker` -> `response_generator` -> `END`

From `query_clarifier`:
*   Target: `END` (Wait for user input)

---

## 5. Tool Usage Rules

*   **Strict Grounding**: The agent MUST NOT invent products. All detailed attributes (dimensions, material) must come from the `get_product_details` tool output.
*   **Price Awareness**: Always check the current price from the tool before mentioning it. Do not cache prices in long-term memory.
*   **Internal Reasoning vs. Tool Call**:
    *   *Reasoning*: Mapping "summer vibes" to "sunglasses" or "bright colors".
    *   *Tool Call*: Finding specific "yellow aviator sunglasses" in stock.

**Available Tools List**:
1.  `catalog_search(query: str, filters: dict)`
2.  `get_product_details(product_id: str)`
3.  `add_to_cart(product_id: str, quantity: int)`
4.  `get_cart_summary()`

---

## 6. User Experience Constraints

*   **Conciseness**: Chat text should be < 60 words. Rely on UI components (carousels) for heavy lifting.
*   **Pagination**: Only recommend 3-5 items at a time. If user asks "more", use pagination tokens or offset (handle in `search_params`).
*   **Tone**: "Helpful Expert". Enthusiastic but professional.
*   **Visuals**: Always trigger a `UI_component` signal when products are discussed so the frontend knows to render cards.

---

## 7. Failure & Edge Cases

*   **Zero Results**:
    *   *Logic*: If `product_retriever` returns [], DO NOT say "I found nothing."
    *   *Action*: Automatically relax constraints (remove the most restrictive filter, e.g., brand) and re-run search.
    *   *Response*: "I couldn't find exact matches for 'Red Gucci Watch under $50', but here are some red watches within that budget."
*   **Intent Switch**:
    *   If user starts checkout then says "Wait, I need earrings too", the `intent_analyzer` must catch this switch to `DISCOVER` mode without losing cart state.
*   **Hallucination Guard**:
    *   If user asks about a product NOT in `last_search_results` or context, the agent must reply: "I'm not sure which product you're referring to. Could you select one from the list?"
