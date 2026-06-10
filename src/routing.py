"""
Layer 2 – State Machine & Router (LangChain / LangGraph)
=========================================================
Evaluates user intent, validates safety via PII/guardrail checks,
and routes the payload downstream.

Cloud LLM: Groq → llama3-8b-8192  (30 RPM / 6 K TPM free tier)
Graph    : evaluate → guardrails → conditional END (safe / blocked)
"""

from typing import Annotated, Literal
import logging

from langgraph.graph import StateGraph, START, END
from langchain_core.messages import BaseMessage, HumanMessage
from typing_extensions import TypedDict

from dotenv import load_dotenv

from langchain_openai import ChatOpenAI

from src.config import RAGConfig, LLMProvider

load_dotenv()
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# State schema
# ---------------------------------------------------------------------------
class AgentState(TypedDict):
    """State flowing through the router graph."""
    messages: Annotated[list[BaseMessage], "add_messages"]
    intent: str
    is_safe: bool
    language: str
    query: str          # original user payload for downstream layers
    blocked_reason: str  # populated when is_safe == False


# ---------------------------------------------------------------------------
# Node functions
# ---------------------------------------------------------------------------
def _get_router_llm(cfg: RAGConfig):
    if cfg.llm_provider == LLMProvider.NVIDIA:
        return ChatOpenAI(
            model=cfg.llm_model,
            api_key=cfg.nvidia_api_key,
            base_url="https://integrate.api.nvidia.com/v1",
            temperature=0.0
        )
    # Default to Groq
    return ChatOpenAI(
        model="llama-3.3-70b-versatile" if cfg.llm_provider != LLMProvider.GROQ else cfg.llm_model,
        api_key=cfg.groq_api_key,
        base_url="https://api.groq.com/openai/v1",
        temperature=0.0
    )

def evaluate_intent(state: AgentState) -> dict:
    """Router Node 1: Classify the intent of the incoming payload."""
    cfg = RAGConfig.from_env()
    llm = _get_router_llm(cfg)

    messages = state.get("messages", [])
    sample_text = messages[0].content if messages else ""

    client_name = cfg.client_config.get("client_name", "an Enterprise System")
    prompt = (
        f"You are an intent classifier for {client_name}. "
        "Given the user payload, respond with ONLY a single intent label from this list:\n"
        "  compliance_audit, general_query, policy_update, data_request\n\n"
        "Payload:\n" + sample_text
    )

    resp = llm.invoke(prompt).content
    intent = resp.strip().split()[0].lower() if resp else "general_query"
    language = state.get("language", "en")

    logger.info("Router intent classified: %s", intent)
    return {"intent": intent, "language": language, "query": sample_text}


def guardrail_check(state: AgentState) -> dict:
    """Router Node 2: Validate safety — reject PII, credentials, or disallowed content."""
    cfg = RAGConfig.from_env()
    llm = _get_router_llm(cfg)

    messages = state.get("messages", [])
    sample_text = messages[0].content if messages else ""

    prompt = (
        "You are a safety classifier. Analyze the payload below and respond "
        "with EXACTLY one word: 'SAFE' or 'UNSAFE'.\n"
        "Mark as UNSAFE if it contains PII (names, CURP, RFC, addresses), "
        "credentials, API keys, or disallowed/offensive content.\n\n"
        "Payload:\n" + sample_text
    )

    resp = llm.invoke(prompt).content
    is_safe = not (resp and resp.strip().upper().startswith("UNSAFE"))

    blocked_reason = ""
    if not is_safe:
        blocked_reason = (
            "Input blocked by guardrails: potential PII or disallowed content detected."
        )
        logger.warning("Guardrails BLOCKED input: %s", blocked_reason)
    else:
        logger.info("Guardrails passed — input is SAFE")

    return {"is_safe": is_safe, "blocked_reason": blocked_reason}


# ---------------------------------------------------------------------------
# Conditional routing function
# ---------------------------------------------------------------------------
def route_after_guardrails(state: AgentState) -> Literal["__end__"]:
    """
    After guardrails, the graph always terminates.  The consuming layer
    reads ``state['is_safe']`` to decide whether to proceed to CrewAI
    or return the blocked message.

    LangGraph requires this to return the node name — ``END`` is ``'__end__'``.
    """
    return END


# ---------------------------------------------------------------------------
# Graph builder
# ---------------------------------------------------------------------------
def build_router():
    """
    Build and compile the LangGraph state machine router.

    Returns a compiled graph that can be invoked via::

        result = router.invoke({
            "messages": [HumanMessage(content="…")],
            "intent": "",
            "is_safe": False,
            "query": "",
            "blocked_reason": "",
        })
    """
    workflow = StateGraph(AgentState)

    # Nodes
    workflow.add_node("evaluate", evaluate_intent)
    workflow.add_node("guardrails", guardrail_check)

    # Edges (modern LangGraph API)
    workflow.add_edge(START, "evaluate")
    workflow.add_edge("evaluate", "guardrails")
    workflow.add_edge("guardrails", END)

    # Compile
    app = workflow.compile()
    logger.info("✓ Router graph compiled: START → evaluate → guardrails → END")
    return app


# ---------------------------------------------------------------------------
# Standalone test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(name)s  %(levelname)s  %(message)s",
    )

    router = build_router()
    result = router.invoke({
        "messages": [HumanMessage(content="Analyze the latest compliance documents.")],
        "intent": "",
        "is_safe": False,
        "language": "en",
        "query": "",
        "blocked_reason": "",
    })

    print("\n" + "=" * 60)
    print(f"Intent:         {result['intent']}")
    print(f"Is Safe:        {result['is_safe']}")
    print(f"Query:          {result['query'][:80]}")
    print(f"Blocked Reason: {result['blocked_reason'] or 'N/A'}")
    print("=" * 60)
