"""Optional tracing with Langfuse (Day 12).

Tracing is ON only when LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY are set (in .env) and the
`langfuse` package is installed; REGINTEL_TRACING=0 turns it off (the tests do this). When it is
off, every helper here is a no-op, so CI and anyone without a Langfuse account run unchanged.

What is traced:
  * rag.answer / agent.run  - one trace per question; the question is recorded AFTER PII masking;
  * every LLM call          - via Langfuse's drop-in OpenAI client (prompt, output, tokens, latency);
  * the LangGraph agent     - via Langfuse's LangChain callback (each step and tool call).
"""
import os

from dotenv import load_dotenv

load_dotenv()


def enabled():
    if os.getenv("REGINTEL_TRACING", "1") == "0":
        return False
    if not (os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY")):
        return False
    try:
        import langfuse  # noqa: F401
    except ImportError:
        return False
    return True


def observe(name):
    """Decorator: record the function as a traced step (no-op when tracing is off)."""
    if not enabled():
        return lambda fn: fn
    from langfuse import observe as lf_observe
    return lf_observe(name=name)


def langchain_callbacks():
    """Callbacks for LangChain / LangGraph runs (empty list when tracing is off)."""
    if not enabled():
        return []
    from langfuse.langchain import CallbackHandler
    return [CallbackHandler()]


def openai_class():
    """The OpenAI client class: Langfuse's traced drop-in when tracing is on, else the plain one."""
    if enabled():
        try:
            from langfuse.openai import OpenAI
            return OpenAI
        except ImportError:
            pass
    from openai import OpenAI
    return OpenAI


def shutdown():
    """Send any buffered traces before a short-lived script exits."""
    if enabled():
        from langfuse import get_client
        get_client().shutdown()
