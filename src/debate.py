"""
Layer 5 – AutoGen v0.4 Adversarial Sandbox
============================================
Two debate agents stress-test the CrewAI draft report through a
structured adversarial loop before delivering
the final, polished enterprise artifact.

Cloud LLM : Groq  → llama-3.3-70b-versatile  via OpenAI-compat endpoint
             (30 RPM / 12 K TPM / 1 K RPD free tier)
Debate cap: 3 turns (6 messages total → well within rate limits)
"""

import asyncio
import logging
import os

from dotenv import load_dotenv

from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.teams import RoundRobinGroupChat
from autogen_agentchat.conditions import MaxMessageTermination
from autogen_agentchat.ui import Console
from autogen_ext.models.openai import OpenAIChatCompletionClient
from src.config import RAGConfig

load_dotenv()
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
MAX_DEBATE_TURNS = 1  # 1 round-robin turn = 2 messages total


# ---------------------------------------------------------------------------
# Model client factory
# ---------------------------------------------------------------------------
def _build_llm_client(scenario: str = None) -> OpenAIChatCompletionClient:
    """
    Build an AutoGen v0.4 model client pointing at the configured provider's
    OpenAI-compatible REST API.
    """
    from src.config import RAGConfig, LLMProvider
    cfg = RAGConfig.from_env(scenario=scenario)

    if cfg.llm_provider == LLMProvider.NVIDIA:
        api_key = cfg.nvidia_api_key
        base_url = "https://integrate.api.nvidia.com/v1"
        model_name = cfg.llm_model
    elif cfg.llm_provider == LLMProvider.GOOGLE_AI:
        api_key = cfg.google_api_keys[0] if cfg.google_api_keys else None
        base_url = "https://generativelanguage.googleapis.com/v1beta/openai/"
        model_name = cfg.llm_model.replace("models/", "")
    else:
        api_key = cfg.groq_api_key
        base_url = "https://api.groq.com/openai/v1"
        model_name = cfg.llm_model.replace("groq/", "")

    if not api_key:
        raise ValueError(f"API key for {cfg.llm_provider.value} not set in environment.")

    client = OpenAIChatCompletionClient(
        model=model_name,
        base_url=base_url,
        api_key=api_key,
        model_info={
            "vision": False,
            "function_calling": True,
            "json_output": True,
            "family": "unknown",
            "structured_output": True,
        },
    )
    return client


# Defaults for system prompts are fetched from the YAML config.

def _get_autogen_config(scenario: str = None):
    cfg = RAGConfig.from_env(scenario=scenario)
    return cfg.client_config.get("autogen", {})

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
async def run_adversarial_sandbox(draft_report: str, query: str = "", scenario: str = None, message_queue: asyncio.Queue = None) -> str:
    """
    Execute the AutoGen adversarial review of the CrewAI draft.

    Args:
        draft_report: The initial Markdown draft from CrewAI.
        query: The user's query context.
        scenario: The UI selected scenario.
        message_queue: Optional queue to report progress.
    Returns:
        The final debated output as a Markdown string.
    """
    logger.info("Initializing AutoGen Adversarial Sandbox...")
    client = _build_llm_client(scenario=scenario)
    autogen_cfg = _get_autogen_config(scenario=scenario)
    
    gov_name = autogen_cfg.get("evaluator_name", "Government_Evaluator")
    gov_sys = autogen_cfg.get("evaluator_system", "You are the evaluator.")
    comp_name = autogen_cfg.get("defender_name", "Company_Defender")
    comp_sys = autogen_cfg.get("defender_system", "You are the defender.")

    # -- Agents ---------------------------------------------------------------
    government_evaluator = AssistantAgent(
        name=gov_name,
        model_client=client,
        system_message=gov_sys,
    )

    company_defender = AssistantAgent(
        name=comp_name,
        model_client=client,
        system_message=comp_sys,
    )

    # -- Termination ----------------------------------------------------------
    # MaxMessageTermination counts individual messages.
    # 3 turns × 2 agents = 6 messages max.
    termination = MaxMessageTermination(max_messages=MAX_DEBATE_TURNS * 2)

    # -- Group chat -----------------------------------------------------------
    team = RoundRobinGroupChat(
        participants=[government_evaluator, company_defender],
        termination_condition=termination,
        max_turns=MAX_DEBATE_TURNS,
    )

    # -- Compose the task prompt ----------------------------------------------
    task_prompt = autogen_cfg.get("task_prompt", "{crewai_draft}").replace(
        "{crewai_draft}", draft_report
    ).replace(
        "{user_query}", query
    )

    logger.info(
        "Starting adversarial sandbox: %d turns",
        MAX_DEBATE_TURNS,
    )

    # -- Execute with streaming console output --------------------------------
    stream = team.run_stream(task=task_prompt)
    
    final_output = ""
    debate_history = ""
    # Collect messages and optionally stream previews
    async for message in stream:
        if message_queue:
            source = getattr(message, "source", "")
            content = getattr(message, "content", "")
            if isinstance(content, str) and content and type(message).__name__ == "TextMessage":
                preview = content.replace("\n", " ").strip()
                if len(preview) > 100:
                    preview = preview[:97] + "..."
                if source:
                    await message_queue.put(f"Debate [{source}]: {preview}")
        
        # Capture the final result from the TaskResult
        if hasattr(message, "messages") and message.messages:
            debate_history = "\n".join([f"{msg.source}: {msg.content}" for msg in message.messages])
            
    if not debate_history:
        # Fallback if we didn't capture TaskResult correctly
        logger.warning("No final message captured from stream, falling back.")
        debate_history = "No debate recorded."

    # -- Final Rewrite --------------------------------------------------------
    if message_queue:
        await message_queue.put("Debate [Editor]: Applying legal/HR recommendations to finalize response...")

    from autogen_core.models import UserMessage, SystemMessage
    rewrite_prompt = f"""You are the final editor for the HR department. 
Your task is to rewrite the original HR draft to incorporate the valid recommendations from the debate.
Crucially: If a recommendation asks you to provide information that is NOT in the original draft, IGNORE IT. You must not hallucinate new policies or timelines.

Additionally, analyze the following User Query to determine its primary language. You MUST rewrite the ENTIRE final response so that it is consistently and exclusively in the language of the User Query. Translate any headers, labels, or content that are in a different language into the User Query's language.

User Query:
{query}

Original Draft:
{draft_report}

Debate History:
{debate_history}

Return ONLY the finalized, professional Markdown response in the detected language. Do not include meta-commentary about the rewrite process."""

    try:
        rewrite_response = await client.create(messages=[UserMessage(content=rewrite_prompt, source="user")])
        final_output = rewrite_response.content
    except Exception as e:
        logger.error(f"Rewrite failed: {e}")
        final_output = draft_report

    # -- Cleanup --------------------------------------------------------------
    await client.close()

    logger.info("✓ Adversarial sandbox complete.")

    return final_output


# ---------------------------------------------------------------------------
# Standalone execution helper
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(name)s  %(levelname)s  %(message)s",
    )

    _sample_draft = """\
# Enterprise Audit Report

## Executive Summary
Identified 3 critical findings and 5 minor observations in the provided documents.

## Compliance Findings
1. The documents lack proper quality standard specifications.
2. Delivery timelines are inconsistent.

## Conclusion
We recommend addressing these risks before proceeding.
"""

    result = asyncio.run(run_adversarial_sandbox(_sample_draft))
    print("\n" + "=" * 72)
    print("FINAL ADVERSARIAL OUTPUT")
    print("=" * 72)
    print(result)
