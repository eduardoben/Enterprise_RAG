"""
Layer 1 – Enterprise Gateway (Semantic Kernel)
================================================
Central executive interface that orchestrates the full compliance pipeline:

    User Query → Router (L2) → CrewAI (L4) → AutoGen (L5) → Final Report

The Semantic Kernel wraps the entire pipeline as a native plugin, exposing
it as a single callable function for enterprise integration.

Cloud LLM: Groq → llama3-8b-8192 via SK's OpenAI-compatible connector
           (reuses the same free-tier Groq endpoint as the router)
"""

import asyncio
import logging
import os
import json

from dotenv import load_dotenv

from semantic_kernel import Kernel
from semantic_kernel.connectors.ai.open_ai import OpenAIChatCompletion
from semantic_kernel.connectors.ai.function_choice_behavior import FunctionChoiceBehavior
from semantic_kernel.functions import kernel_function
from openai import AsyncOpenAI, RateLimitError

from langchain_core.messages import HumanMessage

from src.routing import build_router
from src.crew_analysis import build_compliance_crew
from src.debate import run_adversarial_sandbox
from src.config import RAGConfig

load_dotenv()
logger = logging.getLogger(__name__)



# ---------------------------------------------------------------------------
# Compliance Plugin — wraps the full multi-orchestrator pipeline
# ---------------------------------------------------------------------------
class CompliancePlugin:
    """
    A Native Semantic Kernel Plugin that acts as the bridge between
    the enterprise interface and the underlying multi-agent pipeline.

    Pipeline flow:
        1. Layer 2 (Router)   → intent classification + guardrails
        2. Layer 4 (CrewAI)   → legal audit + technical review
        3. Layer 5 (AutoGen)  → adversarial refinement
    """

    @kernel_function(
        description=(
            "Triggers the full enterprise AI agent pipeline: Router → CrewAI → AutoGen. "
            "Returns a validated enterprise-ready audit report."
        ),
        name="run_full_compliance_pipeline",
    )
    def run_full_compliance_pipeline(self, query: str) -> str:
        """Execute the end-to-end compliance pipeline synchronously."""

        logger.info("=" * 60)
        logger.info("ENTERPRISE GATEWAY — Pipeline triggered")
        logger.info("Query: %s", query[:120])
        logger.info("=" * 60)

        # ── Layer 2: Router (intent + guardrails) ─────────────────────
        logger.info("▶ Layer 2: Running Router (intent + guardrails)...")
        router = build_router()
        router_result = router.invoke({
            "messages": [HumanMessage(content=query)],
            "intent": "",
            "is_safe": False,
            "query": "",
            "blocked_reason": "",
        })

        intent = router_result.get("intent", "unknown")
        is_safe = router_result.get("is_safe", False)
        blocked_reason = router_result.get("blocked_reason", "")

        logger.info("  Intent:  %s", intent)
        logger.info("  Is Safe: %s", is_safe)

        if not is_safe:
            blocked_msg = (
                f"⛔ Pipeline blocked by Layer 2 guardrails.\n"
                f"Reason: {blocked_reason}\n"
                f"No further processing will occur."
            )
            logger.warning(blocked_msg)
            return blocked_msg

        # ── Layer 4: CrewAI (legal + technical audit) ─────────────────
        logger.info("▶ Layer 4: Running CrewAI Analysis Workforce...")
        crew = build_compliance_crew(query)
        crew_result = crew.kickoff()

        # Extract the raw markdown draft from the CrewAI result
        draft_report = (
            crew_result.raw
            if hasattr(crew_result, "raw")
            else str(crew_result)
        )
        logger.info(
            "  CrewAI draft generated: %d characters", len(draft_report)
        )

        # ── Layer 5: AutoGen (adversarial sandbox) ────────────────────
        logger.info("▶ Layer 5: Running AutoGen Adversarial Sandbox...")

        # Handle nested async: if we're already in an event loop, use it;
        # otherwise create a new one.
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            # We're inside an async context — schedule as a coroutine
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                final_report = pool.submit(
                    asyncio.run, run_adversarial_sandbox(draft_report, query)
                ).result()
        else:
            final_report = asyncio.run(run_adversarial_sandbox(draft_report, query))
        logger.info(
            "  Final report generated: %d characters", len(final_report)
        )

        logger.info("=" * 60)
        logger.info("ENTERPRISE GATEWAY — Pipeline complete ✓")
        logger.info("=" * 60)

        return final_report


# ---------------------------------------------------------------------------
# Streaming Orchestrator (for API SSE)
# ---------------------------------------------------------------------------
async def run_pipeline_stream(query: str, scenario: str = None, language: str = "en"):
    """
    An async generator that orchestrates the pipeline and yields JSON-encoded 
    Server-Sent Events (SSE) representing progress and final results.
    """
    import json
    
    yield json.dumps({"event": "status", "data": "Pipeline triggered. Classifying intent..."})
    await asyncio.sleep(0.1)
    
    # Layer 2: Router
    router = build_router()
    # Ensure this runs without blocking the main event loop
    loop = asyncio.get_running_loop()
    router_result = await loop.run_in_executor(None, lambda: router.invoke({
        "messages": [HumanMessage(content=query)],
        "intent": "",
        "is_safe": False,
        "language": language,
        "query": "",
        "blocked_reason": "",
    }))
    
    intent = router_result.get("intent", "unknown")
    is_safe = router_result.get("is_safe", False)
    
    if not is_safe:
        blocked_reason = router_result.get("blocked_reason", "Safety violations")
        msg = f"⛔ Pipeline blocked: {blocked_reason}"
        yield json.dumps({"event": "error", "data": msg})
        return
        
    yield json.dumps({"event": "status", "data": f"Intent recognized: {intent}. Booting up Analysis Workforce..."})
    
    msg_queue = asyncio.Queue()

    def crew_callback(step):
        # A simple callback to notify that a step occurred
        try:
            msg = "CrewAI agent completed a step."
            if hasattr(step, "agent"):
                msg = f"CrewAI [{step.agent}]: Analyzing documents..."
            loop.call_soon_threadsafe(msg_queue.put_nowait, msg)
        except Exception:
            pass

    # Layer 4: CrewAI
    crew = build_compliance_crew(query, scenario=scenario, step_callback=crew_callback)
    crew_task = loop.run_in_executor(None, crew.kickoff)

    while not crew_task.done():
        try:
            get_task = asyncio.create_task(msg_queue.get())
            done, pending = await asyncio.wait(
                [get_task, crew_task], 
                return_when=asyncio.FIRST_COMPLETED
            )
            if get_task in done:
                msg = get_task.result()
                yield json.dumps({"event": "status", "data": msg})
            else:
                get_task.cancel()
        except Exception:
            break

    crew_result = await crew_task
    draft_report = crew_result.raw if hasattr(crew_result, "raw") else str(crew_result)
    
    yield json.dumps({"event": "draft", "data": draft_report})
    yield json.dumps({"event": "status", "data": "Draft generated. Running Adversarial Sandbox..."})
    
    # Layer 5: AutoGen
    autogen_task = asyncio.create_task(run_adversarial_sandbox(draft_report, query, scenario=scenario, message_queue=msg_queue))
    
    while not autogen_task.done():
        try:
            get_task = asyncio.create_task(msg_queue.get())
            done, pending = await asyncio.wait(
                [get_task, autogen_task], 
                return_when=asyncio.FIRST_COMPLETED
            )
            if get_task in done:
                msg = get_task.result()
                yield json.dumps({"event": "status", "data": msg})
            else:
                get_task.cancel()
        except Exception:
            break

    final_report = await autogen_task
    
    if language.lower() not in ["en", "english"]:
        yield json.dumps({"event": "status", "data": f"Translating final report to {language}..."})
        
        cfg = RAGConfig.from_env()
        sk_model = cfg.llm_model if cfg.llm_provider != "GROQ" else "llama-3.3-70b-versatile"
        from openai import AsyncOpenAI
        sk_client = AsyncOpenAI(
            api_key=cfg.nvidia_api_key if cfg.llm_provider == "NVIDIA" else cfg.groq_api_key,
            base_url="https://integrate.api.nvidia.com/v1" if cfg.llm_provider == "NVIDIA" else "https://api.groq.com/openai/v1",
        )
        
        translation_prompt = f"Translate the following Markdown report into {language}. Keep the Markdown formatting intact:\n\n{final_report}"
        translated_result = await sk_client.chat.completions.create(
            model=sk_model,
            messages=[{"role": "user", "content": translation_prompt}],
            temperature=0.0
        )
        final_report = translated_result.choices[0].message.content

    yield json.dumps({"event": "status", "data": "Finalizing report..."})
    yield json.dumps({"event": "final", "data": final_report})


# ---------------------------------------------------------------------------
# Gateway main — enterprise entry point
# ---------------------------------------------------------------------------
async def main():
    """Enterprise Gateway acting as the central executive interface."""

    # Initialize the core Semantic Kernel
    kernel = Kernel()

    # Enterprise prompt from configuration
    cfg = RAGConfig.from_env()
    
    # Configure the AI Service connector based on the selected .env provider
    if cfg.llm_provider == "NVIDIA":
        sk_api_key = cfg.nvidia_api_key
        sk_base_url = "https://integrate.api.nvidia.com/v1"
        sk_model = cfg.llm_model
    else:
        sk_api_key = cfg.groq_api_key
        sk_base_url = "https://api.groq.com/openai/v1"
        # If the user selected Google, fallback the Semantic Kernel routing gateway to Groq
        sk_model = cfg.llm_model if cfg.llm_provider == "GROQ" else "llama-3.3-70b-versatile"

    if not sk_api_key:
        raise ValueError(f"API Key for {cfg.llm_provider} not set in environment.")

    # Build a custom AsyncOpenAI client
    sk_client = AsyncOpenAI(
        api_key=sk_api_key,
        base_url=sk_base_url,
    )

    service = OpenAIChatCompletion(
        service_id="default",
        ai_model_id=sk_model,
        async_client=sk_client,
    )

    # Register the AI completion engine
    kernel.add_service(service)

    # Register our compliance pipeline as a native plugin
    plugin = kernel.add_plugin(
        plugin_name="ComplianceGateway",
        plugin_instance=CompliancePlugin(),
    )

    # Extract execution settings bound to our configured LLM service
    req_settings = kernel.get_prompt_execution_settings_from_service_id("default")
    req_settings.function_choice_behavior = FunctionChoiceBehavior.Auto()

    client_config = cfg.client_config
    prompt = client_config.get("gateway", {}).get(
        "prompt",
        "Analyze the provided enterprise documents..."
    )

    # Process the external enterprise request via the semantic engine
    try:
        result = await kernel.invoke_prompt(
            prompt=prompt,
            settings=req_settings,
        )
    except RateLimitError as e:
        error_msg = (
            "Groq API Rate Limit Exceeded (via Semantic Kernel Gateway): "
            "You have hit the 30 RPM free-tier limit. "
            "Please wait a minute and try again."
        )
        logger.error(f"{error_msg} Details: {e}")
        raise RuntimeError(f"{error_msg} Underlying error: {e}") from e
    except Exception as e:
        error_str = str(e).lower()
        if "429" in error_str or "rate limit" in error_str:
            error_msg = (
                "API Rate Limit Exceeded: "
                "A free-tier rate limit was hit. "
                "Please wait a minute and try again."
            )
            logger.error(f"{error_msg} Details: {e}")
            raise RuntimeError(f"{error_msg} Underlying error: {e}") from e
        raise

    print("\n" + "█" * 72)
    print("█" + " FINAL EXECUTED ARTIFACT ".center(70) + "█")
    print("█" * 72)
    print(result)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(name)s  %(levelname)s  %(message)s",
    )
    asyncio.run(main())