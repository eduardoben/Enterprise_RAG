"""
Layer 4 – CrewAI Analysis Workforce
====================================
Role-based specialist agents that audit enterprise documents
against the designated knowledge base and domain configurations.

Cloud LLM : Groq  → llama-3.3-70b-versatile  (30 RPM / 12 K TPM free tier)
RAG Tool  : LlamaIndex query engine  → Pinecone "enterprise-knowledge" index
"""

import logging

from dotenv import load_dotenv

from crewai import Agent, Crew, LLM, Process, Task
from crewai.tools import tool

from src.config import RAGConfig
from src.ingestion import get_query_engine

load_dotenv()
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Native CrewAI tool – wraps LlamaIndex query engine
# ---------------------------------------------------------------------------
@tool("Query Enterprise Knowledge Base")
def query_enterprise_knowledge(question: str) -> str:
    """
    Searches the enterprise Pinecone vector index ('enterprise-knowledge')
    Searches the enterprise vector index
    for regulatory, legal, and technical knowledge extracted from enterprise
    documents. Use this tool whenever you need factual context
    to perform your audit.

    Args:
        question: A natural-language query describing the information needed.

    Returns:
        The most relevant context retrieved from the knowledge base.
    """
    cfg = RAGConfig.from_env()

    # Use the centralized query engine factory from Layer 3
    query_engine = get_query_engine(
        pipeline_name=cfg.llamacloud_pipeline_name,
        config=cfg,
        similarity_top_k=5,
    )

    logger.info("CrewAI tool querying enterprise-knowledge: %s", question[:120])
    
    # Use the retriever directly to bypass LlamaIndex's internal LLM summarization.
    # This saves an entire LLM roundtrip and gives CrewAI the exact raw text to analyze.
    nodes = query_engine.retriever.retrieve(question)
    
    raw_text = "\n\n---\n\n".join([n.node.text for n in nodes])
    if not raw_text.strip():
        return "No relevant context found. Try different keywords."
    return raw_text


from crewai import LLM

# Monkeypatch to fix CrewAI Issue #5886: cache_breakpoint unconditionally added to all providers
try:
    import crewai.llms.cache as _crewai_cache
    _crewai_cache.mark_cache_breakpoint = lambda msg: msg
except ImportError:
    pass


# ---------------------------------------------------------------------------
# LLM configuration (CrewAI native provider string)
# ---------------------------------------------------------------------------
def _build_llm(scenario: str = None) -> LLM:
    """Return a CrewAI LLM instance backed by the configured provider."""
    import os
    from src.config import RAGConfig, LLMProvider
    cfg = RAGConfig.from_env(scenario=scenario)
    
    if cfg.llm_provider == LLMProvider.NVIDIA:
        model_str = f"openai/{cfg.llm_model}"
        base_url = "https://integrate.api.nvidia.com/v1"
        api_key = cfg.nvidia_api_key
    elif cfg.llm_provider == LLMProvider.GOOGLE_AI:
        # LiteLLM natively supports gemini/ prefix for Google AI Studio
        model_str = f"gemini/{cfg.llm_model.replace('models/', '')}"
        base_url = None
        api_key = cfg.google_api_keys[0] if cfg.google_api_keys else None
    else:
        model_str = f"groq/{cfg.llm_model.replace('groq/', '')}"
        base_url = None
        api_key = cfg.groq_api_key

    return LLM(
        model=model_str,
        api_key=api_key,
        base_url=base_url,
        temperature=0.2,
        max_tokens=4096,
    )


# ---------------------------------------------------------------------------
# Agent definitions
# ---------------------------------------------------------------------------
def _build_agents(llm: LLM, config: dict):
    """Instantiate specialist agents from configuration."""
    agent_configs = config.get("crew_agents", [])
    if not agent_configs:
        raise ValueError("No 'crew_agents' found in client configuration.")

    agents = {}
    for ac in agent_configs:
        agent = Agent(
            role=ac["role"],
            goal=ac["goal"],
            backstory=ac["backstory"],
            tools=[query_enterprise_knowledge],
            llm=llm,
            verbose=True,
            allow_delegation=False,
            max_iter=3,  # Prevent infinite tool-calling loops
        )
        agents[ac["id"]] = agent
    return agents


# ---------------------------------------------------------------------------
# Task definitions
# ---------------------------------------------------------------------------
def _build_tasks(agents_dict: dict, config: dict, query: str = ""):
    """Create the sequential task pipeline from configuration."""
    task_configs = config.get("crew_tasks", [])
    if not task_configs:
        raise ValueError("No 'crew_tasks' found in client configuration.")

    tasks_dict = {}
    tasks_list = []
    
    for tc in task_configs:
        agent_id = tc.get("assigned_agent_id")
        assigned_agent = agents_dict.get(agent_id)
        if not assigned_agent:
            raise ValueError(f"Agent ID '{agent_id}' not found for task '{tc['id']}'.")

        # Resolve context tasks if defined
        context_tasks = []
        context_ids = tc.get("context_task_ids", [])
        for cid in context_ids:
            if cid in tasks_dict:
                context_tasks.append(tasks_dict[cid])

        # Inject query into description and expected output
        description = tc["description"].replace("{user_query}", query)
        expected_output = tc["expected_output"].replace("{user_query}", query)

        task = Task(
            description=description,
            expected_output=expected_output,
            agent=assigned_agent,
            context=context_tasks if context_tasks else None
        )
        tasks_dict[tc["id"]] = task
        tasks_list.append(task)

    return tasks_list


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def build_compliance_crew(query: str = "", scenario: str = None, step_callback=None) -> Crew:
    """
    Assemble the CrewAI workforce for enterprise auditing.

    Returns:
        A configured Crew ready to be kicked off with ``crew.kickoff()``.
    """
    cfg = RAGConfig.from_env(scenario=scenario)
    client_config = cfg.client_config

    llm = _build_llm(scenario=scenario)
    
    logger.info("Initializing CrewAI agents...")
    agents_dict = _build_agents(llm, client_config)

    logger.info("Initializing CrewAI tasks...")
    tasks_list = _build_tasks(agents_dict, client_config, query)

    crew = Crew(
        agents=list(agents_dict.values()),
        tasks=tasks_list,
        process=Process.sequential,
        verbose=True,
        step_callback=step_callback,
    )

    logger.info(
        "✓ Compliance crew assembled: 2 agents, %d tasks, LLM=%s",
        len(tasks_list),
        cfg.llm_model,
    )
    return crew


# ---------------------------------------------------------------------------
# Standalone execution helper
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(name)s  %(levelname)s  %(message)s",
    )
    crew = build_compliance_crew()
    result = crew.kickoff()
    print("\n" + "=" * 72)
    print("CREW OUTPUT")
    print("=" * 72)
    print(result.raw)
