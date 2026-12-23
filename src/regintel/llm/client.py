"""Small LLM client for any OpenAI-compatible API (Groq, Ollama, OpenRouter, ...).

Settings come from .env (never commit real keys):
    LLM_BASE_URL   e.g. https://api.groq.com/openai/v1   or   http://localhost:11434/v1 (Ollama)
    LLM_API_KEY    your key (Ollama accepts any text, e.g. "ollama")
    LLM_MODEL      a model id from your provider's model list
    LLM_MIN_INTERVAL  optional, seconds to wait between calls (helps with free-tier limits)
    LLM_REASONING_EFFORT  optional, "low" / "medium" / "high" for reasoning models (e.g. gpt-oss)
    LLM_JSON_MODE  optional, set to 0 if the model rejects JSON mode (the answer parser still copes)

Every response is cached in data/cache/llm/ (git-ignored), keyed by model + messages, so
re-running an evaluation costs no extra requests.
"""
import hashlib
import json
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from openai import APIConnectionError, APITimeoutError, BadRequestError, RateLimitError

from regintel.obs.tracing import openai_class

load_dotenv()
CACHE_DIR = Path("data/cache/llm")
OpenAI = openai_class()     # Langfuse's traced client when tracing is on, else the plain OpenAI client


class LLM:
    def __init__(self, model=None, base_url=None, api_key=None, use_cache=True):
        self.model = model or os.getenv("LLM_MODEL")
        self.base_url = base_url or os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1")
        key = api_key or os.getenv("LLM_API_KEY")
        if not self.model:
            raise RuntimeError("LLM_MODEL is not set. Add it to .env")
        if not key:
            raise RuntimeError("LLM_API_KEY is not set. Add it to .env (for Ollama use any text)")
        self.client = OpenAI(base_url=self.base_url, api_key=key, timeout=120, max_retries=0)
        self.use_cache = use_cache
        self.min_interval = float(os.getenv("LLM_MIN_INTERVAL", "0"))
        self.reasoning_effort = os.getenv("LLM_REASONING_EFFORT") or None
        self.json_mode = os.getenv("LLM_JSON_MODE", "1") != "0"
        self._last_call = 0.0
        self.calls = 0          # real API calls made (cache hits don't count)

    def _cache_path(self, payload):
        key = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:32]
        return CACHE_DIR / f"{key}.json"

    def chat(self, messages, temperature=0.0, max_tokens=2000, json_mode=True) -> str:
        json_mode = json_mode and self.json_mode
        payload = {"model": self.model, "messages": messages, "temperature": temperature,
                   "max_tokens": max_tokens, "json_mode": json_mode,
                   "reasoning_effort": self.reasoning_effort}
        path = self._cache_path(payload)
        if self.use_cache and path.exists():
            return json.loads(path.read_text(encoding="utf-8"))["content"]

        kwargs = {"model": self.model, "messages": messages,
                  "temperature": temperature, "max_tokens": max_tokens}
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        if self.reasoning_effort:
            kwargs["extra_body"] = {"reasoning_effort": self.reasoning_effort}

        for attempt in range(6):
            wait = self.min_interval - (time.time() - self._last_call)
            if wait > 0:
                time.sleep(wait)
            try:
                self._last_call = time.time()
                resp = self.client.chat.completions.create(**kwargs)
                break
            except RateLimitError:
                delay = min(60, 5 * 2 ** attempt)
                print(f"  rate limited, waiting {delay}s ...")
                time.sleep(delay)
            except (APIConnectionError, APITimeoutError):
                delay = 5 * (attempt + 1)
                print(f"  connection problem, retrying in {delay}s ...")
                time.sleep(delay)
            except BadRequestError as e:
                if json_mode and "json" in str(e).lower():
                    print("  model output failed JSON validation; retrying without JSON mode ...")
                    kwargs.pop("response_format", None)
                    json_mode = False
                    continue
                raise
        else:
            raise RuntimeError("LLM call failed after 6 attempts (rate limit or connection)")

        self.calls += 1
        content = resp.choices[0].message.content or ""
        if not content.strip():
            raise RuntimeError("The model returned an empty answer. If it is a reasoning model, "
                               "set LLM_REASONING_EFFORT=low in .env")
        usage = getattr(resp, "usage", None)
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({
            "model": self.model, "content": content,
            "prompt_tokens": getattr(usage, "prompt_tokens", None),
            "completion_tokens": getattr(usage, "completion_tokens", None),
        }, ensure_ascii=False), encoding="utf-8")
        return content